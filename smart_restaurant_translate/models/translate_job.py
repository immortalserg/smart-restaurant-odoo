import logging

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

PARAM_PREFIX = "smart_restaurant_translate."
MAX_ATTEMPTS = 5

# Models that use sr.auto.translate.mixin (see translated_models.py).
TRANSLATED_MODELS = ("pos.category", "product.template", "sr.kds.station")

# Odoo language codes whose LibreTranslate code is not simply the part before "_".
LANG_OVERRIDES = {
    "zh_CN": "zh-Hans",
    "zh_TW": "zh-Hant",
    "zh_HK": "zh-Hant",
    "pt_BR": "pt-BR",
    "nb_NO": "nb",
}


def libretranslate_code(odoo_lang, supported):
    """Map an Odoo language code to a LibreTranslate code from ``supported``."""
    candidates = [
        LANG_OVERRIDES.get(odoo_lang),
        odoo_lang.replace("_", "-"),
        odoo_lang.split("_")[0],
    ]
    for code in candidates:
        if code and code in supported:
            return code
    return None


class TranslateJob(models.Model):
    """One field of one record to translate into one language."""

    _name = "sr.translate.job"
    _description = "Translation Job"
    _order = "id desc"

    res_model = fields.Char("Model", required=True, index=True)
    res_id = fields.Integer("Record ID", required=True, index=True)
    field_name = fields.Char("Field", required=True)
    source_lang = fields.Char(required=True)
    target_lang = fields.Char(required=True)
    source_text = fields.Text(required=True)
    translated_text = fields.Text()
    state = fields.Selection(
        [
            ("queued", "Queued"),
            ("done", "Done"),
            ("failed", "Failed"),
            ("skipped", "Skipped"),
            ("cancelled", "Cancelled"),
        ],
        default="queued",
        required=True,
        index=True,
    )
    source_checked = fields.Boolean(
        help="The language of the source text was already checked by language detection."
    )
    attempts = fields.Integer(default=0)
    error = fields.Text()
    done_date = fields.Datetime()

    # -- configuration ---------------------------------------------------------

    @api.model
    def _get_settings(self):
        params = self.env["ir.config_parameter"].sudo()
        return {
            "enabled": params.get_bool(PARAM_PREFIX + "enabled"),
            "url": params.get_str(PARAM_PREFIX + "url").strip().rstrip("/"),
            "api_key": params.get_str(PARAM_PREFIX + "api_key"),
            "timeout": params.get_int(PARAM_PREFIX + "timeout") or 20,
            "detect": not params.get_bool(PARAM_PREFIX + "no_detect"),
            "detect_confidence": params.get_int(PARAM_PREFIX + "detect_confidence", 50),
        }

    @api.model
    def _is_enabled(self):
        settings = self._get_settings()
        return settings["enabled"] and bool(settings["url"])

    # -- LibreTranslate HTTP API ------------------------------------------------

    @api.model
    def _lt_request(self, path, payload=None):
        """Call LibreTranslate. GET when ``payload`` is None, otherwise POST JSON."""
        settings = self._get_settings()
        if not settings["url"]:
            raise UserError(self.env._("LibreTranslate URL is not configured."))
        url = settings["url"] + path
        if payload is None:
            response = requests.get(url, timeout=settings["timeout"])
        else:
            if settings["api_key"]:
                payload = dict(payload, api_key=settings["api_key"])
            response = requests.post(url, json=payload, timeout=settings["timeout"])
        if response.status_code >= 400:
            try:
                detail = response.json().get("error") or response.text
            except ValueError:
                detail = response.text
            raise UserError(
                self.env._(
                    "LibreTranslate HTTP %(status)s: %(detail)s",
                    status=response.status_code,
                    detail=detail[:300],
                )
            )
        return response.json()

    @api.model
    def _lt_supported_languages(self):
        return {lang["code"] for lang in self._lt_request("/languages")}

    @api.model
    def _lt_translate(self, text, source, target):
        result = self._lt_request(
            "/translate",
            {"q": text, "source": source, "target": target, "format": "text"},
        )
        return result["translatedText"]

    @api.model
    def _lt_detect(self, text):
        """Return ``[(libretranslate_code, confidence 0-100), ...]``, best first."""
        result = self._lt_request("/detect", {"q": text})
        return [(item["language"], float(item.get("confidence") or 0)) for item in result]

    @api.model
    def _detect_odoo_lang(self, text, supported, cache):
        """Installed Odoo language the text is written in, or None when unsure."""
        if text in cache:
            return cache[text]
        settings = self._get_settings()
        lang = None
        if settings["detect"]:
            installed = {code for code, _name in self.env["res.lang"].get_installed()} | {"en_US"}

            # When several Odoo languages share a code, prefer the main variant
            # (en_US, fr_FR, de_DE, ru_RU) over regional ones (en_GB, fr_BE).
            def main_variant_first(odoo_lang):
                base, _sep, country = odoo_lang.partition("_")
                return (odoo_lang != "en_US" and base.upper() != country, odoo_lang)

            by_code = {}
            for odoo_lang in sorted(installed, key=main_variant_first):
                code = libretranslate_code(odoo_lang, supported)
                if code:
                    by_code.setdefault(code, odoo_lang)
            try:
                detections = self._lt_detect(text)
            except Exception as error:  # noqa: BLE001 — translate from the user's language
                _logger.info("LibreTranslate language detection failed: %s", error)
                detections = []
            if detections:
                code, confidence = detections[0]
                if confidence >= settings["detect_confidence"]:
                    lang = by_code.get(code)
        cache[text] = lang
        return lang

    # -- queue -------------------------------------------------------------------

    @api.model
    def _enqueue(self, record, field_name, source_lang, target_langs, checked=False):
        """Queue translations of ``record.field_name`` from ``source_lang``."""
        record.ensure_one()
        text = record.with_context(lang=source_lang)[field_name]
        Job = self.sudo()
        Job.search(
            [
                ("res_model", "=", record._name),
                ("res_id", "=", record.id),
                ("field_name", "=", field_name),
                ("target_lang", "in", list(target_langs)),
                ("state", "=", "queued"),
            ]
        ).write({"state": "cancelled", "error": "Superseded by a newer source text"})
        if not text or not target_langs:
            return Job
        # Pin the source text to its language. Without an explicit value the language
        # falls back to en_US, and translating into en_US would change the source.
        # StoredTranslations answers every language through fallback, so check the
        # raw dict for an explicit value.
        stored = dict(record.sudo()._get_stored_translations(field_name) or {})
        if source_lang not in stored:
            record.sudo().with_context(sr_translate_auto=True).update_field_translations(
                field_name, {source_lang: text}
            )
        jobs = Job.create(
            [
                {
                    "res_model": record._name,
                    "res_id": record.id,
                    "field_name": field_name,
                    "source_lang": source_lang,
                    "target_lang": lang,
                    "source_text": text,
                    "source_checked": checked,
                }
                for lang in sorted(target_langs)
            ]
        )
        cron = self.env.ref("smart_restaurant_translate.ir_cron_sr_translate", False)
        if cron:
            cron.sudo()._trigger()
        return jobs

    @api.model
    def _cron_process_queue(self, limit=200):
        jobs = self.sudo().search([("state", "=", "queued")], order="id", limit=limit)
        if not jobs or not self._is_enabled():
            return
        try:
            supported = self._lt_supported_languages()
        except Exception as error:  # noqa: BLE001 — service down: keep jobs queued
            _logger.warning("LibreTranslate unavailable: %s", error)
            return
        remaining = len(jobs)
        detect_cache = {}
        for job in jobs:
            job._process(supported, detect_cache)
            remaining -= 1
            self.env["ir.cron"]._commit_progress(1, remaining=remaining)

    def _process(self, supported, detect_cache=None):
        """Translate one job. ``supported``: LibreTranslate language codes."""
        self.ensure_one()
        if self.state != "queued":
            return
        Model = self.env.get(self.res_model)
        record = Model.browse(self.res_id).exists() if Model is not None else None
        if not record:
            self.write({"state": "cancelled", "error": "Record no longer exists"})
            return
        current = record.with_context(lang=self.source_lang)[self.field_name]
        if current != self.source_text:
            self.write({"state": "cancelled", "error": "Source text changed"})
            return
        if self.env["sr.translate.manual"]._is_manual(record, self.field_name, self.target_lang):
            self.write({"state": "skipped", "error": "Translation was edited manually"})
            return
        if not self.source_checked:
            detected = self._detect_odoo_lang(
                self.source_text, supported, {} if detect_cache is None else detect_cache
            )
            if detected and detected != self.source_lang:
                self._resource(record, detected)
                return
        source = libretranslate_code(self.source_lang, supported)
        target = libretranslate_code(self.target_lang, supported)
        if not source or not target:
            missing = self.source_lang if not source else self.target_lang
            self.write(
                {
                    "state": "skipped",
                    "error": f"Language {missing} is not supported by LibreTranslate",
                }
            )
            return
        try:
            text = self._lt_translate(self.source_text, source, target)
        except Exception as error:  # noqa: BLE001 — recorded on the job, retried later
            attempts = self.attempts + 1
            self.write(
                {
                    "attempts": attempts,
                    "error": str(error)[:1000],
                    "state": "failed" if attempts >= MAX_ATTEMPTS else "queued",
                }
            )
            return
        record.sudo().with_context(sr_translate_auto=True).update_field_translations(
            self.field_name, {self.target_lang: text}
        )
        self.write(
            {
                "state": "done",
                "translated_text": text,
                "error": False,
                "done_date": fields.Datetime.now(),
            }
        )

    def _resource(self, record, real_lang):
        """The text was typed in ``real_lang``, not in the writer's language.

        Store it as ``real_lang``, make the writer's language translatable again and
        queue every non-manual language from ``real_lang``.
        """
        Manual = self.env["sr.translate.manual"]
        field_name = self.field_name
        Manual._unmark(record, field_name, [self.source_lang])
        record.sudo().with_context(sr_translate_auto=True).update_field_translations(
            field_name, {real_lang: self.source_text}
        )
        Manual._mark(record, field_name, [real_lang])
        langs = {code for code, _name in self.env["res.lang"].get_installed()} | {"en_US"}
        targets = langs - Manual._manual_langs(record, field_name) - {real_lang}
        self._enqueue(record, field_name, real_lang, targets, checked=True)
        self.write(
            {
                "state": "cancelled",
                "error": f"Text is in {real_lang}; translations queued from {real_lang}",
            }
        )

    def action_retry(self):
        self.filtered(lambda j: j.state in ("failed", "skipped")).write(
            {"state": "queued", "attempts": 0, "error": False}
        )
        cron = self.env.ref("smart_restaurant_translate.ir_cron_sr_translate", False)
        if cron:
            cron.sudo()._trigger()

    def action_open_record(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": self.res_model,
            "res_id": self.res_id,
            "view_mode": "form",
        }


class TranslateManual(models.Model):
    """A translation written by a person; automatic translation never overwrites it."""

    _name = "sr.translate.manual"
    _description = "Manually Edited Translation"

    res_model = fields.Char("Model", required=True, index=True)
    res_id = fields.Integer("Record ID", required=True, index=True)
    field_name = fields.Char("Field", required=True)
    lang = fields.Char("Language", required=True)

    _key_unique = models.Constraint(
        "unique (res_model, res_id, field_name, lang)",
        "This translation is already marked as manual.",
    )

    def _domain_for(self, record, field_name, langs):
        return [
            ("res_model", "=", record._name),
            ("res_id", "=", record.id),
            ("field_name", "=", field_name),
            ("lang", "in", list(langs)),
        ]

    @api.model
    def _is_manual(self, record, field_name, lang):
        return bool(self.sudo().search_count(self._domain_for(record, field_name, [lang])))

    @api.model
    def _manual_langs(self, record, field_name):
        marks = self.sudo().search(
            [
                ("res_model", "=", record._name),
                ("res_id", "=", record.id),
                ("field_name", "=", field_name),
            ]
        )
        return set(marks.mapped("lang"))

    @api.model
    def _mark(self, record, field_name, langs):
        existing = self._manual_langs(record, field_name)
        new = set(langs) - existing
        if new:
            self.sudo().create(
                [
                    {
                        "res_model": record._name,
                        "res_id": record.id,
                        "field_name": field_name,
                        "lang": lang,
                    }
                    for lang in new
                ]
            )

    @api.model
    def _unmark(self, record, field_name, langs):
        self.sudo().search(self._domain_for(record, field_name, langs)).unlink()
