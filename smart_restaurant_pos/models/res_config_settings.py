from odoo import models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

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
