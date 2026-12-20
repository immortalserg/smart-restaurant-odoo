import io

from odoo.tests import BaseCase, tagged

from ..models import catalog_format as fmt

CATALOG = {
    "ingredients": [
        {"name": "Говядина", "category": "Ингредиенты / Мясо", "uom": "kg", "cost": 9.5}
    ],
    "dishes": [
        {
            "name": "Бургер",
            "pos_category": "Еда / Бургеры",
            "price": "12,50",
            "recipe": [
                {"ingredient": "Говядина", "quantity": 0.15, "uom": "kg"},
                {"ingredient": "Сыр", "quantity": "0,03", "mode": "доп", "extra_price": 1.5},
            ],
        }
    ],
}


@tagged("post_install", "-at_install")
class TestCatalogFormat(BaseCase):
    def test_normalize_numbers_modes_and_paths(self):
        catalog, errors = fmt.normalize(CATALOG)
        self.assertEqual(errors, [])
        dish = catalog["dishes"][0]
        self.assertEqual(dish["price"], 12.5)
        self.assertEqual(dish["recipe"][1]["mode"], "extra")
        self.assertEqual(dish["recipe"][1]["quantity"], 0.03)
        self.assertEqual(catalog["ingredients"][0]["category"], "Ингредиенты / Мясо")

    def test_row_errors(self):
        _catalog, errors = fmt.normalize(
            {
                "dishes": [
                    {"name": "X", "recipe": [{"ingredient": "a", "quantity": 0}, {"mode": "zzz"}]}
                ]
            }
        )
        self.assertEqual(len(errors), 3)

    def test_json_and_xlsx_round_trip(self):
        catalog, _errors = fmt.normalize(CATALOG)
        self.assertEqual(fmt.read_file("c.json", fmt.write_json(catalog))[0], catalog)
        self.assertEqual(fmt.read_file("c.xlsx", fmt.write_xlsx(catalog))[0], catalog)

    def test_xlsx_with_russian_headers(self):
        import xlsxwriter  # noqa: PLC0415

        output = io.BytesIO()
        book = xlsxwriter.Workbook(output, {"in_memory": True})
        sheet = book.add_worksheet("Блюда")
        for col, title in enumerate(["Название", "Категория", "Цена"]):
            sheet.write(0, col, title)
        sheet.write_row(1, 0, ["Суп", "Еда", 5])
        recipes = book.add_worksheet("Рецепты")
        recipes.write_row(0, 0, ["Блюдо", "Ингредиент", "Количество", "Тип"])
        recipes.write_row(1, 0, ["Суп", "Лук", 0.1, "можно убрать"])
        recipes.write_row(2, 0, ["Борщ", "Свёкла", 0.1, ""])
        book.close()
        catalog, errors = fmt.read_file("menu.xlsx", output.getvalue())
        self.assertEqual(catalog["dishes"][0]["pos_category"], "Еда")
        self.assertEqual(catalog["dishes"][0]["recipe"][0]["mode"], "removable")
        self.assertEqual(len(errors), 1)  # Борщ is not on the Dishes sheet

    def test_legacy_ingredient_export_is_accepted(self):
        legacy = {
            "schema": fmt.LEGACY_INGREDIENTS_SCHEMA,
            "ingredients": [{"code": "ING-1", "name": "Лук", "category": "Овощи", "uom": "кг"}],
        }
        catalog, errors = fmt.normalize(legacy)
        self.assertEqual(errors, [])
        self.assertEqual(catalog["ingredients"][0]["ref"], "ING-1")

    def test_invalid_files(self):
        for content in (b"not json", b"[1, 2]", b'{"schema": "other"}'):
            with self.subTest(content=content), self.assertRaises(fmt.CatalogFormatError):
                fmt.read_file("x.json", content)
        with self.assertRaises(fmt.CatalogFormatError):
            fmt.read_file("x.xlsx", b"PK broken")
