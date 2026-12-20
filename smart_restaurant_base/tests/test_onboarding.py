from odoo.addons.smart_restaurant_base.models.res_users import PARAM_ONBOARDING
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOnboarding(TransactionCase):
    def _settings(self, value):
        self.env["res.config.settings"].create({"sr_onboarding": value}).execute()

    def test_tours_off_by_default(self):
        admin = self.env.ref("base.user_admin")
        admin.tour_enabled = True
        self.env["res.users"]._sr_apply_onboarding()
        self.assertFalse(admin.tour_enabled)
        user = self.env["res.users"].create({"name": "sr_tour", "login": "sr_tour"})
        self.assertFalse(user.tour_enabled)
        self.assertFalse(self.env["web_tour.tour"].with_user(admin).get_current_tour())

    def test_setting_is_saved_and_off_again_disables(self):
        admin = self.env.ref("base.user_admin")
        self._settings(True)
        self.assertTrue(self.env["ir.config_parameter"].get_bool(PARAM_ONBOARDING))
        admin.tour_enabled = True
        self._settings(False)
        self.assertFalse(self.env["ir.config_parameter"].get_bool(PARAM_ONBOARDING))
        self.assertFalse(admin.tour_enabled)
