from odoo import fields, models

from .menu import PARAM_PUBLIC, PARAM_TOKEN, generate_token


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sr_menu_token = fields.Char("Menu access token", config_parameter=PARAM_TOKEN, readonly=True)
    sr_menu_public = fields.Boolean(
        "Menu without token",
        config_parameter=PARAM_PUBLIC,
        help="Serve the menu screen and menu API without a token. Only for a trusted "
        "local network: anybody who can reach Odoo can then read the menu.",
    )
    sr_menu_board_url = fields.Char("Menu screen", compute="_compute_sr_menu_board_url")

    def _compute_sr_menu_board_url(self):
        base = self.env["ir.config_parameter"].sudo().get_str("web.base.url")
        for settings in self:
            token = "" if settings.sr_menu_public else f"&token={settings.sr_menu_token or ''}"
            lang = self.env.lang or "en_US"
            settings.sr_menu_board_url = f"{base}/smartrestaurant/menu-board?langs={lang}{token}"

    def action_sr_menu_new_token(self):
        self.ensure_one()
        generate_token(self.env)
        return {"type": "ir.actions.client", "tag": "reload"}
