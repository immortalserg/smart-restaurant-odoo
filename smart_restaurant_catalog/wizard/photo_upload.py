import difflib
import io
import re
import zipfile
from pathlib import PurePosixPath

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes

from ..models.catalog_format import key

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_FILES = 2000
SUGGEST_CUTOFF = 0.8


def file_key(filename):
    """Matching key of a file name: no folders/extension, separators as spaces,
    copy suffixes like "(1)" removed, case-insensitive."""
    stem = PurePosixPath(filename.replace("\\", "/")).stem
    stem = re.sub(r"\s*\(\d+\)$", "", stem)
    stem = re.sub(r"[_\-.]+", " ", stem)
    return key(stem)


class PhotoUpload(models.TransientModel):
    _name = "sr.catalog.photo.upload"
    _description = "Upload Product Photos"

    attachment_ids = fields.Many2many("ir.attachment", string="Photos or ZIP archives")
    target = fields.Selection(
        [("dish", "Dishes"), ("ingredient", "Ingredients"), ("all", "Dishes and ingredients")],
        default="dish",
        required=True,
    )
    only_missing = fields.Boolean(
        "Only products without a photo", help="Do not replace photos that already exist."
    )
    state = fields.Selection(
        [("upload", "Upload"), ("preview", "Preview"), ("done", "Done")], default="upload"
    )
    line_ids = fields.One2many("sr.catalog.photo.line", "wizard_id", string="Photos")
    summary = fields.Char(readonly=True)

    def _products(self):
        domain = {
            "dish": [("available_in_pos", "=", True), ("sr_is_ingredient", "=", False)],
            "ingredient": [("sr_is_ingredient", "=", True)],
            "all": ["|", ("available_in_pos", "=", True), ("sr_is_ingredient", "=", True)],
        }[self.target]
        return self.env["product.template"].search(domain)

    def _index(self, products):
        """Map of matching keys (names in every active language, references) to products."""
        index = {}
        langs = {code for code, _name in self.env["res.lang"].get_installed()} | {"en_US"}
        for lang in langs:
            for product in products.with_context(lang=lang):
                index.setdefault(key(product.name), set()).add(product.id)
                index.setdefault(file_key(product.name + ".x"), set()).add(product.id)
        for product in products:
            if product.default_code:
                index.setdefault(key(product.default_code), set()).add(product.id)
        return index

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
                    if member.suffix.lower() not in IMAGE_EXTENSIONS:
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
            if PurePosixPath(name).suffix.lower() not in IMAGE_EXTENSIONS:
                yield name, False, self.env._("Not an image")
            elif len(raw) > MAX_IMAGE_BYTES:
                yield name, False, self.env._("Image is larger than 15 MB")
            else:
                yield name, BinaryBytes(raw, filename=name), False

    def action_preview(self):
        self.ensure_one()
        if not self.attachment_ids:
            raise UserError(self.env._("Add photos or a ZIP archive first."))
        products = self._products()
        index = self._index(products)
        keys = list(index)
        self.line_ids.unlink()
        lines, taken = [], set()
        for sequence, (filename, data, error) in enumerate(self._image_files()):
            line = {"sequence": sequence, "filename": filename, "image": data, "to_apply": False}
            if error:
                line.update(status="invalid", note=error)
                lines.append(line)
                continue
            match_key = file_key(filename)
            ids = index.get(match_key) or set()
            if len(ids) > 1:
                line.update(status="ambiguous", note=self.env._("Several products have this name"))
            elif ids:
                line.update(status="matched", product_tmpl_id=next(iter(ids)), to_apply=True)
            else:
                close = difflib.get_close_matches(match_key, keys, n=1, cutoff=SUGGEST_CUTOFF)
                candidates = index[close[0]] if close else set()
                if len(candidates) == 1:
                    line.update(
                        status="suggested",
                        product_tmpl_id=next(iter(candidates)),
                        note=self.env._("Similar name; tick Apply to confirm"),
                    )
                else:
                    line.update(status="unmatched", note=self.env._("Choose the product"))
            product_id = line.get("product_tmpl_id")
            if product_id and line["to_apply"]:
                if product_id in taken:
                    line.update(
                        status="duplicate",
                        to_apply=False,
                        note=self.env._("Another photo is already matched to this product"),
                    )
                elif (
                    self.only_missing and self.env["product.template"].browse(product_id).image_128
                ):
                    line.update(to_apply=False, note=self.env._("Already has a photo"))
                taken.add(product_id)
            lines.append(line)
        self.write({"state": "preview", "line_ids": [(0, 0, line) for line in lines]})
        self._update_summary()
        return self._reopen()

    def action_apply(self):
        self.ensure_one()
        done = 0
        ready = self.line_ids.filtered(
            lambda rec: rec.to_apply and rec.product_tmpl_id and rec.image
        )
        for line in ready:
            line.product_tmpl_id.image_1920 = line.image
            line.result = "done"
            done += 1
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
    product_tmpl_id = fields.Many2one("product.template", "Product")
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

    @api.onchange("product_tmpl_id")
    def _onchange_product(self):
        for line in self:
            if line.product_tmpl_id and line.status in (
                "unmatched",
                "ambiguous",
                "suggested",
                "duplicate",
            ):
                line.status = "manual"
                line.to_apply = True
                line.note = False
