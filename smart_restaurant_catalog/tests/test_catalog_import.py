import base64
import json

from odoo.tests import TransactionCase, tagged

from ..models import catalog_format as fmt

CATALOG = {
    "ingredients": [
        {
            "name": "Beef",
            "category": "Ingredients / Meat",
            "uom": "kg",
            "cost": 9.5,
            "ref": "ING-BEEF",
        },
        {"name": "Onion", "category": "Ingredients / Vegetables", "uom": "кг"},
        {"name": "Cheese", "category": "Ingredients / Dairy", "uom": "kg"},
        {"name": "Bun", "category": "Ingredients / Bakery", "uom": "шт"},
    ],
    "dishes": [
        {
            "name": "Burger",
            "pos_category": "Food / Burgers",
            "price": 12.5,
            "ref": "D-BURGER",
            "recipe": [
                {"ingredient": "Bun", "quantity": 1},
                {"ingredient": "Beef", "quantity": 150, "uom": "g"},
                {"ingredient": "Onion", "quantity": 0.02, "mode": "removable"},
                {"ingredient": "Cheese", "quantity": 0.03, "mode": "extra", "extra_price": 1.5},
            ],
        },
        {"name": "Cola", "pos_category": "Drinks", "price": 3},
    ],
}


@tagged("post_install", "-at_install")
class TestCatalogImport(TransactionCase):
    def _import(self, catalog, filename="menu.json", update_existing=True, apply=True):
        content = (
            fmt.write_xlsx(catalog) if filename.endswith(".xlsx") else json.dumps(catalog).encode()
        )
        wizard = self.env["sr.catalog.import"].create(
            {
                "file": base64.b64encode(content).decode(),
                "filename": filename,
                "update_existing": update_existing,
            }
        )
        wizard.action_preview()
        if apply:
            wizard.action_apply()
        return wizard

    def _status(self, wizard):
        return {line.name: line.status for line in wizard.line_ids}

    def _product(self, name):
        return self.env["product.template"].search([("name", "=", name)])

    def test_create_everything(self):
        wizard = self._import(CATALOG)
        self.assertEqual(set(self._status(wizard).values()), {"create"})
        self.assertEqual(set(wizard.line_ids.mapped("result")), {"done"})
        beef = self._product("Beef")
        self.assertTrue(beef.sr_is_ingredient and beef.is_storable and not beef.available_in_pos)
        self.assertEqual(beef.uom_id, self.env.ref("uom.product_uom_kgm"))
        self.assertEqual(beef.categ_id.name, "Meat")
        self.assertEqual(beef.categ_id.parent_id.name, "Ingredients")
        self.assertEqual(beef.default_code, "ING-BEEF")
        self.assertEqual(beef.standard_price, 9.5)
        self.assertEqual(self._product("Bun").uom_id, self.env.ref("uom.product_uom_unit"))
        burger = self._product("Burger")
        self.assertTrue(burger.available_in_pos and burger.sale_ok and not burger.sr_is_ingredient)
        self.assertEqual(burger.list_price, 12.5)
        self.assertEqual(burger.pos_categ_ids.name, "Burgers")
        self.assertEqual(burger.pos_categ_ids.parent_id.name, "Food")
        bom = self.env["sr.catalog.import"]._kit_bom(burger)
        self.assertEqual(bom.type, "phantom")
        lines = {line.product_id.name: line for line in bom.bom_line_ids}
        self.assertEqual(set(lines), {"Bun", "Beef", "Onion"})
        self.assertEqual(lines["Beef"].uom_id, self.env.ref("uom.product_uom_gram"))
        self.assertEqual(lines["Beef"].product_qty, 150)
        self.assertTrue(lines["Onion"].sr_removable)
        self.assertFalse(lines["Bun"].sr_removable)
        self.assertEqual(burger.sr_extra_ids.ingredient_id.name, "Cheese")
        self.assertEqual(burger.sr_extra_ids.extra_price, 1.5)
        self.assertFalse(self.env["sr.catalog.import"]._kit_bom(self._product("Cola")))

    def test_second_import_is_unchanged(self):
        self._import(CATALOG)
        wizard = self._import(CATALOG, apply=False)
        self.assertEqual(set(self._status(wizard).values()), {"unchanged"})

    def test_export_then_import_is_unchanged(self):
        self._import(CATALOG)
        for file_format in ("json", "xlsx"):
            export = self.env["sr.catalog.export"].create({"file_format": file_format})
            exported = fmt.read_file(
                "x." + file_format,
                fmt.write_xlsx(export._catalog())
                if file_format == "xlsx"
                else fmt.write_json(export._catalog()),
            )[0]
            self.assertEqual(len(exported["dishes"]), 2)
            self.assertEqual(
                len(exported["dishes"][0]["recipe"]) + len(exported["dishes"][1]["recipe"]), 4
            )
            wizard = self._import(exported, filename="x." + file_format, apply=False)
            self.assertEqual(set(self._status(wizard).values()), {"unchanged"}, file_format)

    def test_update_price_category_and_recipe(self):
        self._import(CATALOG)
        changed = json.loads(json.dumps(CATALOG))
        burger = changed["dishes"][0]
        burger["price"] = 13.9
        burger["pos_category"] = "Food / Specials"
        burger["recipe"][1]["quantity"] = 180
        wizard = self._import(changed, apply=False)
        line = wizard.line_ids.filtered(lambda rec: rec.name == "Burger")
        self.assertEqual(line.status, "update")
        self.assertIn("Price", line.changes)
        self.assertIn("Recipe", line.changes)
        self.assertIn("POS category", line.changes)
        wizard.action_apply()
        product = self._product("Burger")
        self.assertEqual(product.list_price, 13.9)
        self.assertEqual(product.pos_categ_ids.name, "Specials")
        bom = self.env["sr.catalog.import"]._kit_bom(product)
        self.assertEqual(len(bom), 1)
        self.assertEqual(
            bom.bom_line_ids.filtered(lambda rec: rec.product_id.name == "Beef").product_qty, 180
        )

    def test_update_existing_off_keeps_products(self):
        self._import(CATALOG)
        changed = json.loads(json.dumps(CATALOG))
        changed["dishes"][1]["price"] = 4
        wizard = self._import(changed, update_existing=False)
        self.assertEqual(wizard.line_ids.filtered(lambda rec: rec.name == "Cola").status, "update")
        self.assertEqual(self._product("Cola").list_price, 3)

    def test_match_by_reference_renames_nothing_and_updates(self):
        self._import(CATALOG)
        changed = {
            "ingredients": [{"name": "Beef patty", "ref": "ING-BEEF", "uom": "kg", "cost": 11}]
        }
        wizard = self._import(changed)
        self.assertEqual(wizard.line_ids.status, "update")
        self.assertEqual(self._product("Beef").standard_price, 11)

    def test_errors_are_reported_and_skipped(self):
        bad = {
            "ingredients": [
                {"name": "Salt", "uom": "pinch"},
                {"name": "Pepper", "uom": "kg"},
                {"name": "pepper", "uom": "kg"},
            ],
            "dishes": [
                {"name": "Soup", "price": 5, "recipe": [{"ingredient": "Water", "quantity": 1}]},
                {
                    "name": "Stew",
                    "price": 7,
                    "recipe": [{"ingredient": "Pepper", "quantity": 1, "uom": "Units"}],
                },
                {"name": "Pepper", "price": 1},
                {"name": "Tea", "price": 2},
            ],
        }
        wizard = self._import(bad)
        status = {
            (line.kind, line.name): (line.status, line.error or "") for line in wizard.line_ids
        }
        self.assertIn("Unknown unit", status["ingredient", "Salt"][1])
        self.assertIn("Duplicate", status["ingredient", "pepper"][1])
        self.assertIn("not found", status["dish", "Soup"][1])
        self.assertIn("does not fit", status["dish", "Stew"][1])
        self.assertEqual(status["dish", "Tea"][0], "create")
        self.assertTrue(self._product("Tea"))
        self.assertFalse(self._product("Soup"))
        self.assertFalse(self._product("Salt"))

    def test_dish_name_conflicts_with_ingredient(self):
        self._import(CATALOG)
        wizard = self._import({"dishes": [{"name": "beef", "price": 1}]}, apply=False)
        self.assertEqual(wizard.line_ids.status, "error")
        self.assertIn("ingredient", wizard.line_ids.error)

    def test_recipe_uses_existing_ingredients(self):
        self._import({"ingredients": CATALOG["ingredients"]})
        wizard = self._import({"dishes": [CATALOG["dishes"][0]]})
        self.assertEqual(wizard.line_ids.result, "done")
        bom = self.env["sr.catalog.import"]._kit_bom(self._product("Burger"))
        self.assertEqual(len(bom.bom_line_ids), 3)


@tagged("post_install", "-at_install")
class TestUnitPrecision(TransactionCase):
    def test_grams_of_kg_ingredients_do_not_round_to_zero(self):
        precision = self.env.ref("uom.decimal_product_uom")
        precision.digits = 2
        self.env["decimal.precision"]._sr_ensure_unit_precision()
        self.assertEqual(precision.digits, 3)
        kg = self.env.ref("uom.product_uom_kgm")
        gram = self.env.ref("uom.product_uom_gram")
        self.assertTrue(gram._compute_quantity(4, kg, rounding_method="HALF-UP"))
        precision.digits = 5
        self.env["decimal.precision"]._sr_ensure_unit_precision()
        self.assertEqual(precision.digits, 5, "a finer precision is kept")
