import io
import os
import zipfile
from pathlib import PurePosixPath

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes

from ..models.photo_folder import TARGETS, scan_folder
from ..models.photo_match import MAX_IMAGE_BYTES, PhotoMatcher, file_key, is_image_name

__all__ = ["PhotoLine", "PhotoUpload", "file_key"]

MAX_FILES = 2000


class PhotoUpload(models.TransientModel):
    _name = "sr.catalog.photo.upload"
    _description = "Upload Product Photos"

    source = fields.Selection(
        [("upload", "Files from this computer"), ("folder", "Photo folder on the server")],
        default="upload",
        required=True,
    )
    folder = fields.Char(compute="_compute_folder")
    attachment_ids = fields.Many2many("ir.attachment", string="Photos or ZIP archives")
    target = fields.Selection(TARGETS, default="dish", required=True)
    only_missing = fields.Boolean(
        "Only products without a photo", help="Do not replace photos that already exist."
    )
    state = fields.Selection(
        [("upload", "Upload"), ("preview", "Preview"), ("done", "Done")], default="upload"
    )
    line_ids = fields.One2many("sr.catalog.photo.line", "wizard_id", string="Photos")
    summary = fields.Char(readonly=True)

    @api.depends("source")
    def _compute_folder(self):
        folder = self.env["sr.photo.file"]._folder()
        for wizard in self:
            wizard.folder = folder

    def _folder_files(self):
        """Yield (filename, target, BinaryValue, error) for the images of the photo folder."""
        folder = self.env["sr.photo.file"]._check_folder()
        for count, (relative, target, path) in enumerate(scan_folder(folder), 1):
            if count > MAX_FILES:
                raise UserError(self.env._("At most %s photos at once", MAX_FILES))
            try:
                size = os.path.getsize(path)
                if size > MAX_IMAGE_BYTES:
                    yield relative, target, False, self.env._("Image is larger than 15 MB")
                    continue
                with open(path, "rb") as handle:
                    data = handle.read()
            except OSError as error:
                yield relative, target, False, str(error)
                continue
            yield relative, target, BinaryBytes(data, filename=PurePosixPath(relative).name), False

    def _files(self):
        if self.source == "folder":
            yield from self._folder_files()
            return
        for filename, data, error in self._image_files():
            yield filename, self.target, data, error

    def _image_files(self):
        """Yield (filename, BinaryValue, error) for every uploaded image, ZIPs unpacked."""
        count = 0
        for attachment in self.attachment_ids:
            raw = attachment.raw.content if attachment.raw else b""
            name = attachment.name or ""
            if name.lower().endswith(".zip") or raw[:2] == b"PK":
                try:
                    archive = zipfile.ZipFile(io.BytesIO(raw))
                except zipfile.BadZipFile:
                    yield name, False, self.env._("Not a valid ZIP archive")
                    continue
                for info in archive.infolist():
                    member = PurePosixPath(info.filename)
                    if info.is_dir() or member.name.startswith(".") or "__MACOSX" in member.parts:
                        continue
                    count += 1
                    if count > MAX_FILES:
                        raise UserError(self.env._("At most %s photos at once", MAX_FILES))
                    if not is_image_name(member.name):
                        yield member.name, False, self.env._("Not an image")
                    elif info.file_size > MAX_IMAGE_BYTES:
                        yield member.name, False, self.env._("Image is larger than 15 MB")
                    else:
                        yield (
                            member.name,
                            BinaryBytes(archive.read(info), filename=member.name),
                            False,
                        )
                continue
            count += 1
            if count > MAX_FILES:
                raise UserError(self.env._("At most %s photos at once", MAX_FILES))
            if not is_image_name(name):
                yield name, False, self.env._("Not an image")
            elif len(raw) > MAX_IMAGE_BYTES:
                yield name, False, self.env._("Image is larger than 15 MB")
            else:
                yield name, BinaryBytes(raw, filename=name), False

    def action_preview(self):
        self.ensure_one()
        if self.source == "upload" and not self.attachment_ids:
            raise UserError(self.env._("Add photos or a ZIP archive first."))
        matchers = {}
        self.line_ids.unlink()
        lines, taken = [], set()
        notes = {
            "suggested": self.env._("Similar name; tick Apply to confirm"),
            "ambiguous": self.env._("Several records have this name"),
            "unmatched": self.env._("Choose the record"),
        }
        for sequence, (filename, target, data, error) in enumerate(self._files()):
            line = {
                "sequence": sequence,
                "filename": filename,
                "line_target": target,
                "image": data,
                "to_apply": False,
            }
            if error:
                line.update(status="invalid", note=error)
                lines.append(line)
                continue
            if target not in matchers:
                matchers[target] = PhotoMatcher(self.env, target)
            matcher = matchers[target]
            status, record_id = matcher.match(filename)
            line.update(status=status, note=notes.get(status, False))
            if record_id:
                field = "pos_category_id" if target == "category" else "product_tmpl_id"
                line[field] = record_id
            if status == "matched":
                line["to_apply"] = True
                if (matcher.model, record_id) in taken:
                    line.update(
                        status="duplicate",
                        to_apply=False,
                        note=self.env._("Another photo is already matched to this record"),
                    )
                elif self.only_missing and matcher.has_image(record_id):
                    line.update(to_apply=False, note=self.env._("Already has a photo"))
                taken.add((matcher.model, record_id))
            lines.append(line)
        self.write({"state": "preview", "line_ids": [(0, 0, line) for line in lines]})
        self._update_summary()
        return self._reopen()

    def action_apply(self):
        self.ensure_one()
        done = 0
        ready = self.line_ids.filtered(
            lambda rec: rec.to_apply and rec._target_record() and rec.image
        )
        Files = self.env["sr.photo.file"].with_context(sr_photo_sync=True)
        for line in ready:
            target = line._target_record()
            if target._name == "pos.category":
                target.image_512 = line.image
            else:
                target.image_1920 = line.image
            line.result = "done"
            done += 1
            if self.source == "folder":
                # remember the file so the automatic sync does not save it again
                Files._remember(
                    line.filename, line.line_target, target, manual=line.status != "matched"
                )
        self.attachment_ids.unlink()
        self.state = "done"
        self.summary = self.env._("%(done)s photos saved.", done=done)
        return self._reopen()

    def action_back(self):
        self.ensure_one()
        self.line_ids.unlink()
        self.write({"state": "upload", "summary": False})
        return self._reopen()

    def _update_summary(self):
        lines = self.line_ids
        self.summary = self.env._(
            "%(total)s files: %(matched)s matched, %(suggested)s suggested, "
            "%(other)s need attention",
            total=len(lines),
            matched=len(lines.filtered(lambda rec: rec.status == "matched")),
            suggested=len(lines.filtered(lambda rec: rec.status == "suggested")),
            other=len(
                lines.filtered(
                    lambda rec: rec.status in ("ambiguous", "unmatched", "invalid", "duplicate")
                )
            ),
        )

    def _reopen(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "name": self.env._("Upload photos"),
        }


class PhotoLine(models.TransientModel):
    _name = "sr.catalog.photo.line"
    _description = "Uploaded Product Photo"
    _order = "sequence, id"

    wizard_id = fields.Many2one("sr.catalog.photo.upload", required=True, ondelete="cascade")
    sequence = fields.Integer()
    filename = fields.Char("File")
    image = fields.Image(max_width=1920, max_height=1920)
    line_target = fields.Selection(TARGETS, "For")
    product_tmpl_id = fields.Many2one("product.template", "Product")
    pos_category_id = fields.Many2one("pos.category", "POS category")
    status = fields.Selection(
        [
            ("matched", "Matched"),
            ("suggested", "Suggested"),
            ("manual", "Chosen manually"),
            ("ambiguous", "Ambiguous"),
            ("unmatched", "Not found"),
            ("duplicate", "Duplicate"),
            ("invalid", "Invalid file"),
        ]
    )
    note = fields.Char()
    to_apply = fields.Boolean("Apply")
    result = fields.Selection([("done", "Saved")])

    def _target_record(self):
        self.ensure_one()
        if self.line_target == "category":
            return self.pos_category_id
        return self.product_tmpl_id

    @api.onchange("product_tmpl_id", "pos_category_id")
    def _onchange_product(self):
        for line in self:
            if line._target_record() and line.status in (
                "unmatched",
                "ambiguous",
                "suggested",
                "duplicate",
            ):
                line.status = "manual"
                line.to_apply = True
                line.note = False
