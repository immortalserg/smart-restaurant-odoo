from psycopg2 import IntegrityError

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestKdsStation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Category = cls.env["pos.category"]
        cls.food = Category.create({"name": "SR Food"})
        cls.burgers = Category.create({"name": "SR Burgers", "parent_id": cls.food.id})
        cls.drinks = Category.create({"name": "SR Drinks"})
        cls.burger = cls.env["product.product"].create(
            {"name": "SR Burger", "pos_categ_ids": [(6, 0, cls.burgers.ids)]}
        )
        cls.cola = cls.env["product.product"].create(
            {"name": "SR Cola", "pos_categ_ids": [(6, 0, cls.drinks.ids)]}
        )
        cls.pos_a = cls.env["pos.config"].create({"name": "SR POS A"})
        cls.pos_b = cls.env["pos.config"].create({"name": "SR POS B"})
        Station = cls.env["sr.kds.station"]
        Station.with_context(active_test=False).search([]).unlink()
        cls.kitchen = Station.create(
            {"name": "Kitchen", "pos_category_ids": [(6, 0, cls.food.ids)]}
        )
        cls.bar = Station.create(
            {
                "name": "Bar",
                "pos_category_ids": [(6, 0, cls.drinks.ids)],
                "pos_config_ids": [(6, 0, cls.pos_a.ids)],
            }
        )
        cls.expo = Station.create({"name": "Expo"})

    def test_routing_by_category_including_parents(self):
        self.assertTrue(self.kitchen._accepts(self.burger, self.pos_a))
        self.assertFalse(self.kitchen._accepts(self.cola, self.pos_a))

    def test_routing_limited_to_points_of_sale(self):
        self.assertTrue(self.bar._accepts(self.cola, self.pos_a))
        self.assertFalse(self.bar._accepts(self.cola, self.pos_b))

    def test_station_without_filters_accepts_everything(self):
        self.assertTrue(self.expo._accepts(self.burger, self.pos_b))
        self.assertTrue(self.expo._accepts(self.cola, self.pos_a))

    def test_name_unique_per_company(self):
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.env["sr.kds.station"].create({"name": "Kitchen"})
            self.env.flush_all()

    def test_cook_can_read_but_not_write(self):
        cook = self.env["res.users"].create(
            {
                "name": "SR Cook",
                "login": "sr_cook_kds",
                "group_ids": [(6, 0, [self.env.ref("smart_restaurant_base.group_cook").id])],
            }
        )
        station = self.kitchen.with_user(cook)
        self.assertEqual(station.name, "Kitchen")
        with self.assertRaises(AccessError):
            station.write({"name": "Renamed"})
