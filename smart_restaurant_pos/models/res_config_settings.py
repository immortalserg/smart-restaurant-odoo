from odoo import fields, models

from .order_types import PARAM_ORDER_TYPES, apply_order_types, order_types_enabled


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_sr_mode = fields.Boolean(related="pos_config_id.sr_mode", readonly=False)
    pos_sr_language_ids = fields.Many2many(related="pos_config_id.sr_language_ids", readonly=False)
    sr_order_types = fields.Boolean(
        "Order types: eat here / takeaway",
        config_parameter=PARAM_ORDER_TYPES,
        help="Every point of sale offers two order types, 'Eat here' (the default) and "
        "'Takeaway'. They use Odoo's presets.",
    )

    def set_values(self):
        before = order_types_enabled(self.env)
        result = super().set_values()
        after = order_types_enabled(self.env)
        if after != before:
            configs = (
                self.env["pos.config"]
                .sudo()
                .with_context(active_test=False)
                .search([("company_id", "in", self.env.companies.ids)])
            )
            apply_order_types(configs, after)
        return result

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
