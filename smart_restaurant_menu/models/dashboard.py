from odoo import api, models

from .menu import PARAM_PUBLIC, PARAM_TOKEN


class SrDashboard(models.AbstractModel):
    _inherit = "sr.dashboard"

    @api.model
    def _sr_dashboard_sections(self):
        sections = super()._sr_dashboard_sections()
        # The URL carries the menu token: only staff who set up guest screens get it.
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            return sections
        params = self.env["ir.config_parameter"].sudo()
        token = "" if params.get_bool(PARAM_PUBLIC) else params.get_str(PARAM_TOKEN) or ""
        langs = ",".join(code for code, _name in self.env["res.lang"].get_installed())
        url = f"/smartrestaurant/menu-board?langs={langs}"
        if token:
            url += f"&token={token}"
        sections.setdefault("screens", []).append(
            self._sr_url_item(
                url,
                self.env._("Menu screen"),
                "tv",
                self.env._("Dishes and prices for the guests, all languages"),
                sequence=10,
            )
        )
        return sections
