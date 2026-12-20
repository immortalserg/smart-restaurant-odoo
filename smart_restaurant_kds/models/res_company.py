from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    sr_kds_enabled = fields.Boolean(
        "Kitchen display (KDS)",
        default=True,
        help="Orders go to the kitchen screens. Off: the cashier is also the cook and "
        "nothing is sent to the kitchen.",
    )


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sr_kds_enabled = fields.Boolean(related="company_id.sr_kds_enabled", readonly=False)
