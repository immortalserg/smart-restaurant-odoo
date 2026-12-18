"""Photos taken from a server folder (for example /share over Samba in Home Assistant).

Layout of the folder:
    dishes/        photos of dishes
    ingredients/   photos of ingredients
    categories/    pictures of POS categories
    (other files)  dishes or ingredients
File names are matched like in the upload wizard. Odoo keeps its own copy of each
picture, so the files can later be changed or removed without breaking anything.
"""

import hashlib
import logging
import os
from pathlib import Path, PurePosixPath

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes

from .photo_match import MAX_IMAGE_BYTES, PhotoMatcher, is_image_name

_logger = logging.getLogger(__name__)

FOLDER_PARAM = "smart_restaurant_catalog.photo_folder"
DEFAULT_FOLDER = "/share/smartrestaurant/photos"
MAX_FOLDER_FILES = 5000
SUBFOLDER_TARGETS = {
    "dishes": "dish",
    "dish": "dish",
    "блюда": "dish",
    "plats": "dish",
    "ingredients": "ingredient",
    "ingredient": "ingredient",
    "ингредиенты": "ingredient",
    "categories": "category",
    "category": "category",
    "категории": "category",
    "catégories": "category",
}
TARGETS = [
    ("dish", "Dishes"),
    ("ingredient", "Ingredients"),
    ("all", "Dishes and ingredients"),
    ("category", "POS categories"),
]


def scan_folder(folder):
    """Yield (relative path, target, absolute path) of the images in the folder.

    Hidden files and symbolic links are skipped; a top-level subfolder named like a
    target (dishes, ingredients, categories, or their Russian/French names) sets the
    target of everything under it, other files go to "all".
    """
    root = Path(folder)
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name
            for name in dirnames
            if not name.startswith(".") and not os.path.islink(os.path.join(dirpath, name))
        )
        relative_dir = PurePosixPath(Path(dirpath).relative_to(root).as_posix())
        top = relative_dir.parts[0].casefold() if relative_dir.parts else ""
        target = SUBFOLDER_TARGETS.get(top, "all")
        for filename in sorted(filenames):
            path = os.path.join(dirpath, filename)
            if filename.startswith(".") or os.path.islink(path) or not is_image_name(filename):
                continue
            count += 1
            if count > MAX_FOLDER_FILES:
                _logger.warning("Photo folder: more than %s images, rest ignored", MAX_FOLDER_FILES)
                return
            relative = (relative_dir / filename).as_posix().removeprefix("./")
            yield relative, target, path


class PhotoFile(models.Model):
    _name = "sr.photo.file"
    _description = "Photo Folder File"
    _order = "state_order, path"

    path = fields.Char("File", required=True, readonly=True)
    target = fields.Selection(TARGETS, "For", required=True, readonly=True)
    product_tmpl_id = fields.Many2one("product.template", "Product", ondelete="set null")
    pos_category_id = fields.Many2one("pos.category", "POS category", ondelete="set null")
    manual = fields.Boolean(
        "Chosen manually", readonly=True, help="Matched by hand, not by the file name."
    )
    state = fields.Selection(
        [
            ("synced", "Saved"),
            ("suggested", "Suggested"),
            ("ambiguous", "Ambiguous"),
            ("unmatched", "Not found"),
            ("duplicate", "Duplicate"),
            ("invalid", "Invalid file"),
        ],
        required=True,
        readonly=True,
    )
    state_order = fields.Integer(compute="_compute_state_order", store=True)
    note = fields.Char(readonly=True)
    checksum = fields.Char(readonly=True)
    size = fields.Integer(readonly=True)
    mtime = fields.Float(readonly=True)
    synced_on = fields.Datetime("Saved on", readonly=True)
    image_128 = fields.Image("Picture", compute="_compute_image_128")

    _path_unique = models.Constraint("unique (path)", "This file is already listed.")

    @api.depends("state")
    def _compute_state_order(self):
        order = {"synced": 9}
        for record in self:
            record.state_order = order.get(record.state, 0)

    @api.depends("product_tmpl_id", "pos_category_id")
    def _compute_image_128(self):
        for record in self:
            target = record._target_record()
            record.image_128 = target.image_128 if target else False

    def _target_record(self):
        self.ensure_one()
        if self.target == "category":
            return self.pos_category_id
        return self.product_tmpl_id

    def _target_vals(self, record_id):
        field = "pos_category_id" if self.target == "category" else "product_tmpl_id"
        return {field: record_id}

    # -- folder ---------------------------------------------------------------

    @api.model
    def _folder(self):
        return (
            self.env["ir.config_parameter"].sudo().get_str(FOLDER_PARAM, DEFAULT_FOLDER)
            or DEFAULT_FOLDER
        )

    @api.model
    def _check_folder(self):
        folder = self._folder()
        if not os.path.isabs(folder):
            raise UserError(self.env._("The photo folder must be an absolute path: %s", folder))
        if not os.path.isdir(folder):
            raise UserError(
                self.env._(
                    "Photo folder %s not found. Create it (with subfolders dishes, "
                    "ingredients, categories) or change it in the settings.",
                    folder,
                )
            )
        return folder

    @staticmethod
    def _read(path):
        with open(path, "rb") as handle:
            return handle.read(MAX_IMAGE_BYTES + 1)

    # -- sync -----------------------------------------------------------------

    @api.model
    def _sync(self, force=False):
        """Bring the photos of the folder into Odoo; return counters."""
        folder = self._check_folder()
        files = list(scan_folder(folder))
        existing = {record.path: record for record in self.search([])}
        present = {relative for relative, _target, _path in files}
        gone = self.browse([record.id for path, record in existing.items() if path not in present])
        gone.unlink()

        owners = {}
        for record in existing.values():
            if record.exists() and record.state == "synced":
                target = record._target_record()
                if target:
                    owners[(target._name, target.id)] = record.path

        matchers = {}
        counts = dict.fromkeys(("saved", "unchanged", "attention", "removed"), 0)
        counts["removed"] = len(gone)
        for relative, target, path in files:
            record = existing.get(relative)
            if target not in matchers:
                matchers[target] = PhotoMatcher(self.env, target)
            result = self._sync_file(
                record, relative, target, path, matchers[target], owners, force=force
            )
            counts[result] += 1
        _logger.info("Photo folder %s: %s", folder, counts)
        return counts

    @api.model
    def _sync_file(self, record, relative, target, path, matcher, owners, force=False):
        """Sync one file; return "saved", "unchanged" or "attention"."""
        try:
            stat = os.stat(path)
        except OSError as error:
            return self._store(record, relative, target, state="invalid", note=str(error))
        file_vals = {"size": stat.st_size, "mtime": stat.st_mtime}
        unchanged_file = (
            record and record.size == stat.st_size and record.mtime == stat.st_mtime
        )
        if (
            record
            and record.state == "synced"
            and unchanged_file
            and record._target_record()
            and not force
        ):
            return "unchanged"
        if stat.st_size > MAX_IMAGE_BYTES:
            return self._store(
                record,
                relative,
                target,
                state="invalid",
                note=self.env._("Image is larger than 15 MB"),
                **file_vals,
            )

        if record and record.manual and record._target_record():
            status, record_id = "matched", record._target_record().id
        else:
            status, record_id = matcher.match(relative)
        if status != "matched":
            notes = {
                "suggested": self.env._("Similar name; check and confirm"),
                "ambiguous": self.env._("Several records have this name"),
                "unmatched": self.env._("No dish, ingredient or category with this name"),
            }
            vals = {"state": status, "note": notes[status], **file_vals}
            vals.update(product_tmpl_id=False, pos_category_id=False)
            if record_id:
                field = "pos_category_id" if target == "category" else "product_tmpl_id"
                vals[field] = record_id
            return self._store(record, relative, target, **vals)

        owner = owners.get((matcher.model, record_id))
        if owner and owner != relative:
            return self._store(
                record,
                relative,
                target,
                state="duplicate",
                note=self.env._("%s is already used for this record", owner),
                **file_vals,
            )
        try:
            data = self._read(path)
        except OSError as error:
            return self._store(record, relative, target, state="invalid", note=str(error))
        checksum = hashlib.sha1(data).hexdigest()
        field = "pos_category_id" if target == "category" else "product_tmpl_id"
        vals = {"checksum": checksum, field: record_id, **file_vals}
        target_record = matcher.browse(record_id)
        same_picture = (
            record
            and record.state == "synced"
            and record.checksum == checksum
            and record._target_record() == target_record
        )
        if same_picture and not force:
            self._store(record, relative, target, state="synced", **vals)
            return "unchanged"
        try:
            with self.env.cr.savepoint():
                target_record[matcher.image_field] = BinaryBytes(
                    data, filename=PurePosixPath(relative).name
                )
                target_record.flush_recordset([matcher.image_field])
        except Exception as error:  # noqa: BLE001 — a broken image must not stop the sync
            _logger.info("Photo folder: %s not saved: %s", relative, error)
            return self._store(
                record,
                relative,
                target,
                state="invalid",
                note=self.env._("Not a readable image"),
                **file_vals,
            )
        owners[(matcher.model, record_id)] = relative
        self._store(
            record,
            relative,
            target,
            state="synced",
            note=False,
            synced_on=fields.Datetime.now(),
            **vals,
        )
        return "saved"

    @api.model
    def _store(self, record, relative, target, **vals):
        if record:
            record.with_context(sr_photo_sync=True).write(vals)
        else:
            self.with_context(sr_photo_sync=True).create(
                {"path": relative, "target": target, **vals}
            )
        return "attention" if vals.get("state") not in ("synced", None) else "saved"

    @api.model
    def _remember(self, relative, target, target_record, manual=False):
        """Record a folder file saved by the upload wizard as synced."""
        path = os.path.join(self._folder(), *PurePosixPath(relative).parts)
        try:
            stat = os.stat(path)
            checksum = hashlib.sha1(self._read(path)).hexdigest()
        except OSError:
            return
        field = "pos_category_id" if target == "category" else "product_tmpl_id"
        vals = {
            "state": "synced",
            "note": False,
            "checksum": checksum,
            "size": stat.st_size,
            "mtime": stat.st_mtime,
            "synced_on": fields.Datetime.now(),
            "manual": manual,
            "product_tmpl_id": False,
            "pos_category_id": False,
        }
        vals[field] = target_record.id
        self._store(self.search([("path", "=", relative)]), relative, target, **vals)

    @api.model
    def _cron_sync(self):
        folder = self._folder()
        if not os.path.isdir(folder):
            _logger.warning("Photo folder %s not found, sync skipped", folder)
            return
        self._sync()

    # -- actions --------------------------------------------------------------

    def action_sync_now(self):
        counts = self._sync()
        return self._notify(counts)

    def action_resync_all(self):
        counts = self._sync(force=True)
        return self._notify(counts)

    def _notify(self, counts):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": self.env._("Photo folder"),
                "message": self.env._(
                    "%(saved)s saved, %(unchanged)s unchanged, %(attention)s need attention, "
                    "%(removed)s removed from the list.",
                    **counts,
                ),
                "type": "success" if not counts["attention"] else "warning",
                "sticky": False,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def action_confirm(self):
        """Use the chosen or suggested record for these files and save the pictures."""
        folder = self._check_folder()
        for record in self:
            if not record._target_record():
                raise UserError(self.env._("Choose the record for %s first.", record.path))
            record.manual = True
        owners = {}
        for record in self.search([("state", "=", "synced")]) - self:
            target = record._target_record()
            if target:
                owners[(target._name, target.id)] = record.path
        matchers = {}
        for record in self:
            if record.target not in matchers:
                matchers[record.target] = PhotoMatcher(self.env, record.target)
            path = os.path.join(folder, *PurePosixPath(record.path).parts)
            self._sync_file(
                record, record.path, record.target, path, matchers[record.target], owners, True
            )
        return True

    def write(self, vals):
        chosen = {"product_tmpl_id", "pos_category_id"} & set(vals)
        if chosen and not self.env.context.get("sr_photo_sync"):
            # picked by hand in the list: remember it, it is saved by "Confirm"
            vals = dict(vals, manual=True)
            if not any(vals[name] for name in chosen):
                vals["manual"] = False
        return super().write(vals)
