from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDashboard(TransactionCase):
    def _user(self, login, *group_xmlids):
        return self.env["res.users"].create(
            {
                "name": login,
                "login": login,
                "group_ids": [(6, 0, [self.env.ref(x).id for x in group_xmlids])],
            }
        )

    def _dashboard(self, user):
        data = self.env["sr.dashboard"].with_user(user).get_dashboard()
        return {section["key"]: section["items"] for section in data["sections"]}

    def _labels(self, items):
        return {item["label"] for item in items}

    def test_manager_sees_pos_catalog_and_config(self):
        manager = self._user("sr_dash_manager", "smart_restaurant_base.group_manager")
        sections = self._dashboard(manager)
        self.assertIn("pos", sections)
        self.assertIn("catalog", sections)
        self.assertIn("Products", self._labels(sections["catalog"]))
        self.assertIn("Points of Sale", self._labels(sections["config"]))
        # Settings and languages are for administrators only.
        self.assertNotIn("Settings", self._labels(sections["config"]))

    def test_admin_sees_settings(self):
        sections = self._dashboard(self.env.ref("base.user_admin"))
        self.assertIn("Settings", self._labels(sections["config"]))
        self.assertIn("Languages", self._labels(sections["config"]))

    def test_cook_sees_no_pos_catalog_or_config(self):
        cook = self._user("sr_dash_cook", "smart_restaurant_base.group_cook")
        sections = self._dashboard(cook)
        for key in ("pos", "catalog", "config"):
            self.assertNotIn(key, sections)

    def test_cashier_opens_registers_but_no_catalog(self):
        cashier = self._user("sr_dash_cashier", "smart_restaurant_base.group_cashier")
        config = self.env["pos.config"].create({"name": "SR dashboard POS"})
        sections = self._dashboard(cashier)
        registers = [i for i in sections["pos"] if i["type"] == "method"]
        self.assertIn(config.id, [i["res_id"] for i in registers])
        self.assertTrue(all(i["method"] == "open_ui" for i in registers))
        self.assertNotIn("catalog", sections)
        self.assertNotIn("config", sections)

    def test_action_item_respects_action_groups(self):
        Dashboard = self.env["sr.dashboard"]
        action = self.env.ref("smart_restaurant_base.action_sr_settings")
        action.group_ids = self.env.ref("base.group_system")
        cook = self._user("sr_dash_cook2", "smart_restaurant_base.group_cook")
        self.assertIsNone(
            Dashboard.with_user(cook)._sr_action_item(
                "smart_restaurant_base.action_sr_settings", "x", "fa-x"
            )
        )
        self.assertIsNone(Dashboard._sr_action_item("smart_restaurant_base.missing", "x", "fa-x"))
