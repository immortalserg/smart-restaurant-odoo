from odoo import api, models


class SrDashboard(models.AbstractModel):
    _inherit = "sr.dashboard"

    @api.model
    def _sr_dashboard_sections(self):
        sections = super()._sr_dashboard_sections()
        if not self.env.user.has_group("point_of_sale.group_pos_manager"):
            return sections
        sections.setdefault("config", []).append(
            self._sr_action_item(
                "smart_restaurant_translate.action_sr_translate_job",
                self.env._("Translation queue"),
                "translate",
                self.env._("Automatic translations with LibreTranslate"),
                sequence=50,
            )
        )
        return sections
