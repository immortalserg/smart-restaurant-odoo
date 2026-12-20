from odoo import api, models

PARAM_ONBOARDING = "smart_restaurant_base.onboarding"


class ResUsers(models.Model):
    _inherit = "res.users"

    def _compute_tour_enabled(self):
        # Odoo's onboarding tours are off unless SmartRestaurant settings turn them on:
        # restaurant staff should not get Odoo's demo pointers, and a tour stuck in the
        # browser after an upgrade breaks every page.
        result = super()._compute_tour_enabled()
        if not self.env["ir.config_parameter"].sudo().get_bool(PARAM_ONBOARDING):
            self.tour_enabled = False
        return result

    @api.model
    def _sr_apply_onboarding(self):
        """Apply the setting to every existing user (install and settings change)."""
        users = self.with_context(active_test=False).sudo().search([("share", "=", False)])
        users._compute_tour_enabled()
