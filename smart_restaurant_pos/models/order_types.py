from odoo import fields, models

PRESET_HERE = "smart_restaurant_pos.preset_eat_here"
PRESET_TAKEAWAY = "smart_restaurant_pos.preset_takeaway"


class ResCompany(models.Model):
    _inherit = "res.company"

    sr_order_types = fields.Boolean(
        "Order types: eat here / takeaway",
        help="Every point of sale of the company offers two order types, 'Eat here' "
        "(the default) and 'Takeaway'. They use Odoo's presets.",
    )

    def write(self, vals):
        result = super().write(vals)
        if "sr_order_types" in vals:
            self._sr_apply_order_types()
        return result

    def _sr_order_type_presets(self):
        return self.env.ref(PRESET_HERE) | self.env.ref(PRESET_TAKEAWAY)

    def _sr_apply_order_types(self):
        """Set the presets of the points of sale of these companies."""
        here = self.env.ref(PRESET_HERE)
        presets = self._sr_order_type_presets()
        for company in self:
            configs = (
                self.env["pos.config"]
                .sudo()
                .with_context(active_test=False)
                .search([("company_id", "=", company.id)])
            )
            if company.sr_order_types:
                configs.write(
                    {
                        "use_presets": True,
                        "default_preset_id": here.id,
                        "available_preset_ids": [(6, 0, presets.ids)],
                    }
                )
            else:
                # Only undo what this setting did: configs with exactly our presets.
                configs.filtered(
                    lambda config: config.use_presets and config.available_preset_ids == presets
                ).write({"use_presets": False})
