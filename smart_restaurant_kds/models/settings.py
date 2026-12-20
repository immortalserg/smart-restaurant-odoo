from odoo import api, fields, models

# A system parameter, not a res.company field: a new res.company column breaks every page
# (login included) until the module is upgraded, so the Home Assistant app could not log in
# to upgrade it.
PARAM_KDS_DISABLED = "smart_restaurant_kds.disabled"


def kds_enabled(env):
    return not env["ir.config_parameter"].sudo().get_bool(PARAM_KDS_DISABLED)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sr_kds_enabled = fields.Boolean(
        "Kitchen display (KDS)",
        help="Orders go to the kitchen screens. Off: the cashier is also the cook and "
        "nothing is sent to the kitchen.",
    )

    @api.model
    def get_values(self):
        values = super().get_values()
        values["sr_kds_enabled"] = kds_enabled(self.env)
        return values

    def set_values(self):
        result = super().set_values()
        self.env["ir.config_parameter"].sudo().set_bool(PARAM_KDS_DISABLED, not self.sr_kds_enabled)
        return result
