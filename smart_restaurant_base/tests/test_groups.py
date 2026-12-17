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
