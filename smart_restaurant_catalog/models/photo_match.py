"""Matching of image file names to dishes, ingredients and POS categories.

Shared by the photo upload wizard and the photo folder sync.
"""

import difflib
import re
from pathlib import PurePosixPath

from .catalog_format import key

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024
SUGGEST_CUTOFF = 0.8

PRODUCT_DOMAINS = {
    "dish": [("available_in_pos", "=", True), ("sr_is_ingredient", "=", False)],
    "ingredient": [("sr_is_ingredient", "=", True)],
    "all": ["|", ("available_in_pos", "=", True), ("sr_is_ingredient", "=", True)],
}

# model name and image field written for each target
TARGET_MODELS = {
    "dish": ("product.template", "image_1920"),
    "ingredient": ("product.template", "image_1920"),
    "all": ("product.template", "image_1920"),
    "category": ("pos.category", "image_512"),
}


def file_key(filename):
    """Matching key of a file name: no folders/extension, separators as spaces,
    copy suffixes like "(1)" removed, case-insensitive."""
    stem = PurePosixPath(filename.replace("\\", "/")).stem
    stem = re.sub(r"\s*\(\d+\)$", "", stem)
    return name_key(stem)


def name_key(name):
    """Matching key of a record name: "_", "-", "." and "/" count as spaces."""
    return key(re.sub(r"[_\-./]+", " ", name or ""))


def is_image_name(filename):
    return PurePosixPath(filename).suffix.lower() in IMAGE_EXTENSIONS


class PhotoMatcher:
    """Index of the records of one target by name (every active language) and Reference."""

    def __init__(self, env, target):
        self.env = env
        self.target = target
        self.model, self.image_field = TARGET_MODELS[target]
        self.index = {}
        records = self._records()
        langs = {code for code, _name in env["res.lang"].get_installed()} | {"en_US"}
        for lang in langs:
            for record in records.with_context(lang=lang):
                names = [record.name]
                if self.model == "pos.category" and record.complete_name:
                    names.append(record.complete_name)
                for name in names:
                    self._add(key(name), record.id)
                    self._add(name_key(name), record.id)
        if self.model == "product.template":
            for record in records:
                if record.default_code:
                    self._add(key(record.default_code), record.id)
                    self._add(name_key(record.default_code), record.id)
        self.keys = list(self.index)

    def _records(self):
        if self.model == "pos.category":
            return self.env["pos.category"].search([])
        return self.env["product.template"].search(PRODUCT_DOMAINS[self.target])

    def _add(self, match_key, record_id):
        if match_key:
            self.index.setdefault(match_key, set()).add(record_id)

    def match(self, filename):
        """Return (status, record_id) with status matched/suggested/ambiguous/unmatched."""
        match_key = file_key(filename)
        ids = self.index.get(match_key) or set()
        if len(ids) > 1:
            return "ambiguous", False
        if ids:
            return "matched", next(iter(ids))
        close = difflib.get_close_matches(match_key, self.keys, n=1, cutoff=SUGGEST_CUTOFF)
        candidates = self.index[close[0]] if close else set()
        if len(candidates) == 1:
            return "suggested", next(iter(candidates))
        return "unmatched", False

    def browse(self, record_id):
        return self.env[self.model].browse(record_id)

    def has_image(self, record_id):
        return bool(self.browse(record_id).image_128)
