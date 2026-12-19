from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestRestaurantGroups(TransactionCase):
    def _user(self, login, group_xmlid):
        return self.env["res.users"].create(
            {
                "name": login,
                "login": login,
                "group_ids": [(6, 0, [self.env.ref(group_xmlid).id])],
            }
        )

    def test_cook_has_no_pos_access(self):
        cook = self._user("sr_cook", "smart_restaurant_base.group_cook")
        self.assertTrue(cook.has_group("base.group_user"))
        self.assertFalse(cook.has_group("point_of_sale.group_pos_user"))

    def test_cashier_is_pos_user_not_manager(self):
        cashier = self._user("sr_cashier", "smart_restaurant_base.group_cashier")
        self.assertTrue(cashier.has_group("point_of_sale.group_pos_user"))
        self.assertFalse(cashier.has_group("point_of_sale.group_pos_manager"))
        self.assertFalse(cashier.has_group("smart_restaurant_base.group_cook"))

    def test_manager_implies_all_roles(self):
        manager = self._user("sr_manager", "smart_restaurant_base.group_manager")
        for xmlid in (
            "smart_restaurant_base.group_cook",
            "smart_restaurant_base.group_cashier",
            "point_of_sale.group_pos_manager",
        ):
            self.assertTrue(manager.has_group(xmlid), xmlid)

    def test_app_menu_for_every_role_submenus_by_role(self):
        root = self.env.ref("smart_restaurant_base.menu_sr_root")
        catalog = self.env.ref("smart_restaurant_base.menu_sr_catalog")
        config = self.env.ref("smart_restaurant_base.menu_sr_config")
        Menu = self.env["ir.ui.menu"]
        manager = self._user("sr_menu_manager", "smart_restaurant_base.group_manager")
        cashier = self._user("sr_menu_cashier", "smart_restaurant_base.group_cashier")
        cook = self._user("sr_menu_cook", "smart_restaurant_base.group_cook")
        plain = self._user("sr_menu_plain", "base.group_user")
        for user in (manager, cashier, cook):
            self.assertIn(root.id, Menu.with_user(user)._visible_menu_ids(), user.login)
        self.assertNotIn(root.id, Menu.with_user(plain)._visible_menu_ids())
        for user in (cashier, cook):
            visible = Menu.with_user(user)._visible_menu_ids()
            self.assertNotIn(catalog.id, visible, user.login)
            self.assertNotIn(config.id, visible, user.login)
        self.assertIn(catalog.id, Menu.with_user(manager)._visible_menu_ids())
        self.assertEqual(root.action, self.env.ref("smart_restaurant_base.action_sr_dashboard"))

    def test_settings_section_renders(self):
        arch = self.env["res.config.settings"].get_views([(False, "form")])["views"]["form"]["arch"]
        self.assertIn('name="smart_restaurant_base"', arch)
