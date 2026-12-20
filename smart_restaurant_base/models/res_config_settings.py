from odoo import fields, models

from .res_users import PARAM_ONBOARDING


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sr_onboarding = fields.Boolean(
        "Odoo onboarding tips",
        config_parameter=PARAM_ONBOARDING,
        help="Odoo's interactive tours for new users. Off by default.",
    )

    def set_values(self):
        params = self.env["ir.config_parameter"].sudo()
        before = params.get_bool(PARAM_ONBOARDING)
        result = super().set_values()
        if params.get_bool(PARAM_ONBOARDING) != before:
            self.env["res.users"]._sr_apply_onboarding()
        return result
