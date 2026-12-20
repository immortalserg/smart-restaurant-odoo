from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_sr_mode = fields.Boolean(related="pos_config_id.sr_mode", readonly=False)
    pos_sr_language_ids = fields.Many2many(related="pos_config_id.sr_language_ids", readonly=False)
    sr_order_types = fields.Boolean(related="company_id.sr_order_types", readonly=False)

    def action_sr_sync_modifiers(self):
        count = self.env["product.template"]._sr_sync_all_modifiers()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": self.env._("Dish modifiers"),
                "message": self.env._("Modifiers rebuilt for %s dishes.", count),
                "type": "success",
                "sticky": False,
            },
        }
