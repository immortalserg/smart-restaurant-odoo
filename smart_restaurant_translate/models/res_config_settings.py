from odoo import fields, models

from .translate_job import PARAM_PREFIX, TRANSLATED_MODELS


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sr_translate_enabled = fields.Boolean(
        "Automatic translation", config_parameter=PARAM_PREFIX + "enabled"
    )
    sr_translate_url = fields.Char("LibreTranslate URL", config_parameter=PARAM_PREFIX + "url")
    sr_translate_api_key = fields.Char(
        "LibreTranslate API key", config_parameter=PARAM_PREFIX + "api_key"
    )
    sr_translate_no_detect = fields.Boolean(
        "Disable language detection",
        config_parameter=PARAM_PREFIX + "no_detect",
        help="By default the language of a new name is detected, so an English name typed "
        "in a Russian interface is translated from English.",
    )
    sr_translate_detect_confidence = fields.Integer(
        "Minimum detection confidence (%)",
        default=50,
        config_parameter=PARAM_PREFIX + "detect_confidence",
    )
    sr_translate_timeout = fields.Integer(
        "Timeout (s)", default=20, config_parameter=PARAM_PREFIX + "timeout"
    )

    def _sr_notify(self, title, message, kind):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": title, "message": message, "type": kind, "sticky": False},
        }

    def action_sr_translate_test(self):
        self.ensure_one()
        self.execute()
        try:
            codes = self.env["sr.translate.job"]._lt_supported_languages()
        except Exception as error:  # noqa: BLE001 — shown to the user
            return self._sr_notify(self.env._("LibreTranslate"), str(error), "danger")
        return self._sr_notify(
            self.env._("LibreTranslate"),
            self.env._("Connected. Languages: %(codes)s", codes=", ".join(sorted(codes))),
            "success",
        )

    def action_sr_translate_existing(self):
        self.ensure_one()
        self.execute()
        source_lang = self.env.lang or "en_US"
        count = sum(
            self.env[model]._sr_translate_existing(source_lang) for model in TRANSLATED_MODELS
        )
        return self._sr_notify(
            self.env._("Automatic translation"),
            self.env._("%(count)s translations queued.", count=count),
            "info",
        )
