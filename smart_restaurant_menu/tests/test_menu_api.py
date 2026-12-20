import base64
import io

from PIL import Image

from odoo.tests import HttpCase, tagged

from ..models.menu import PARAM_PUBLIC, PARAM_TOKEN


def png(width=80, height=60):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "red").save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode()


@tagged("post_install", "-at_install")
class TestMenuApi(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("fr_FR")
        params = cls.env["ir.config_parameter"].sudo()
        params.set_str(PARAM_TOKEN, "test-token")
        params.set_bool(PARAM_PUBLIC, False)
        Category = cls.env["pos.category"]
        cls.food = Category.create({"name": "Food", "sequence": 1, "image_512": png()})
        cls.unused = Category.create({"name": "Unused", "image_512": png()})
        cls.burgers = Category.create({"name": "Burgers", "parent_id": cls.food.id})
        cls.drinks = Category.create({"name": "Drinks", "sequence": 2})
        cls.drinks.update_field_translations("name", {"fr_FR": "Boissons"})
        Template = cls.env["product.template"]
        cls.burger = Template.create(
            {
                "name": "Burger",
                "available_in_pos": True,
                "list_price": 10,
                "pos_categ_ids": [(6, 0, cls.burgers.ids)],
                "image_1920": png(),
                "taxes_id": False,
                "description_sale": "Beef and cheese",
            }
        )
        cls.burger.update_field_translations("name", {"fr_FR": "Hambourgeois"})
        cls.cola = Template.create(
            {
                "name": "Cola",
                "available_in_pos": True,
                "list_price": 3,
                "pos_categ_ids": [(6, 0, cls.drinks.ids)],
                "taxes_id": False,
            }
        )
        cls.hidden = Template.create({"name": "Back office only", "available_in_pos": False})
        if "sr_is_ingredient" in Template._fields:
            cls.ingredient = Template.create(
                {"name": "Beef", "available_in_pos": True, "sr_is_ingredient": True}
            )

    def _get(self, path):
        return self.url_open(path)

    def _menu(self, query="token=test-token"):
        response = self._get(f"/smartrestaurant/api/menu?{query}")
        self.assertEqual(response.status_code, 200, response.text[:300])
        return response.json()

    def test_token_required(self):
        for query in ("", "token=wrong"):
            self.assertEqual(self._get(f"/smartrestaurant/api/menu?{query}").status_code, 403)
            self.assertEqual(self._get(f"/smartrestaurant/menu-board?{query}").status_code, 403)
            url = f"/smartrestaurant/api/image/{self.burger.id}/128?{query}"
            self.assertEqual(self._get(url).status_code, 403)

    def test_menu_content(self):
        data = self._menu()
        names = {dish["name"] for dish in data["dishes"]}
        self.assertEqual(names, {"Burger", "Cola"})
        burger = next(d for d in data["dishes"] if d["name"] == "Burger")
        self.assertEqual(burger["price"], 10)
        self.assertEqual(burger["description"], "Beef and cheese")
        self.assertIn(f"/smartrestaurant/api/image/{self.burger.id}/512?", burger["image"])
        self.assertIn("token=test-token", burger["image"])
        cola = next(d for d in data["dishes"] if d["name"] == "Cola")
        self.assertIsNone(cola["image"])
        self.assertEqual({c["name"] for c in data["categories"]}, {"Food", "Burgers", "Drinks"})
        self.assertEqual(
            self._get("/smartrestaurant/api/menu?token=test-token").headers.get(
                "Access-Control-Allow-Origin"
            ),
            "*",
        )

    def test_language(self):
        data = self._menu("token=test-token&lang=fr_FR")
        self.assertEqual(data["lang"], "fr_FR")
        self.assertIn("Hambourgeois", {d["name"] for d in data["dishes"]})
        self.assertIn("Boissons", {c["name"] for c in data["categories"]})
        self.assertEqual(self._menu("token=test-token&lang=xx_XX")["lang"], "en_US")

    def test_category_filter_includes_children(self):
        data = self._menu(f"token=test-token&categories={self.food.id}")
        self.assertEqual([d["name"] for d in data["dishes"]], ["Burger"])

    def test_price_includes_taxes(self):
        tax = self.env["account.tax"].create(
            {"name": "VAT 10 excl", "amount": 10, "type_tax_use": "sale"}
        )
        self.cola.taxes_id = tax
        cola = next(d for d in self._menu()["dishes"] if d["name"] == "Cola")
        self.assertAlmostEqual(cola["price"], 3.3)

    def test_image(self):
        response = self._get(f"/smartrestaurant/api/image/{self.burger.id}/128?token=test-token")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "image/png")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (80, 60))
        for product, size in ((self.cola, 128), (self.hidden, 128), (self.burger, 300)):
            url = f"/smartrestaurant/api/image/{product.id}/{size}?token=test-token"
            self.assertEqual(self._get(url).status_code, 404, (product.name, size))

    def test_category_image(self):
        categories = {category["id"]: category for category in self._menu()["categories"]}
        self.assertIn(
            f"/smartrestaurant/api/category-image/{self.food.id}?",
            categories[self.food.id]["image"],
        )
        self.assertIsNone(categories[self.drinks.id]["image"])
        url = f"/smartrestaurant/api/category-image/{self.food.id}"
        response = self._get(f"{url}?token=test-token")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "image/png")
        self.assertEqual(self._get(f"{url}?token=wrong").status_code, 403)
        for category in (self.unused, self.drinks):
            url = f"/smartrestaurant/api/category-image/{category.id}?token=test-token"
            self.assertEqual(self._get(url).status_code, 404)

    def test_public_mode(self):
        self.env["ir.config_parameter"].sudo().set_bool(PARAM_PUBLIC, True)
        self.assertEqual(self._get("/smartrestaurant/api/menu").status_code, 200)
        self.assertEqual(self._get("/smartrestaurant/menu-board").status_code, 200)

    def test_menu_board_page(self):
        response = self._get("/smartrestaurant/menu-board?token=test-token&langs=fr_FR")
        self.assertEqual(response.status_code, 200)
        self.assertIn("/smartrestaurant/api/menu", response.text)
        self.assertNotIn("X-Frame-Options", response.headers)

    def test_new_token_and_settings_url(self):
        settings = self.env["res.config.settings"].create({})
        self.assertIn("/smartrestaurant/menu-board?", settings.sr_menu_board_url)
        self.assertIn("token=test-token", settings.sr_menu_board_url)
        settings.action_sr_menu_new_token()
        new = self.env["ir.config_parameter"].sudo().get_str(PARAM_TOKEN)
        self.assertNotEqual(new, "test-token")
        self.assertGreater(len(new), 20)
