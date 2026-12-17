"""SmartRestaurant catalog file format (JSON and XLSX), independent of the ORM.

Canonical structure::

    {
      "schema": "smartrestaurant.catalog.v1",
      "ingredients": [
        {"name": "Beef", "category": "Ingredients / Meat", "uom": "kg",
         "ref": "ING-BEEF", "cost": 9.5}
      ],
      "dishes": [
        {"name": "Burger", "pos_category": "Food / Burgers", "price": 12.5, "uom": "Units",
         "ref": "D-BURGER", "description": "",
         "recipe": [
           {"ingredient": "Beef", "quantity": 0.15, "uom": "kg", "mode": "required"},
           {"ingredient": "Onion", "quantity": 0.02, "uom": "kg", "mode": "removable"},
           {"ingredient": "Cheese", "quantity": 0.03, "uom": "kg", "mode": "extra",
            "extra_price": 1.5}
         ]}
      ]
    }

Ingredients and recipe lines reference each other by name (or by ``ref`` when given).
Categories are paths separated by " / ".
"""

import io
import json
import math

SCHEMA = "smartrestaurant.catalog.v1"
LEGACY_INGREDIENTS_SCHEMA = "smartrestaurant.ingredients.export.v1"
MODES = ("required", "removable", "extra")
MAX_ROWS = 5000

# XLSX sheets and column headers. Several spellings are accepted when reading.
SHEETS = {
    "ingredients": ("Ingredients", ("ingredients", "ингредиенты", "ingrédients")),
    "dishes": ("Dishes", ("dishes", "блюда", "plats")),
    "recipes": ("Recipes", ("recipes", "рецепты", "recettes")),
}
COLUMNS = {
    "ingredients": [
        ("name", "Name", ("name", "название", "nom")),
        ("category", "Category", ("category", "категория", "catégorie")),
        ("uom", "Unit", ("unit", "uom", "единица", "ед.", "unité")),
        ("ref", "Reference", ("reference", "ref", "code", "артикул", "код", "référence")),
        ("cost", "Cost", ("cost", "себестоимость", "цена закупки", "coût")),
    ],
    "dishes": [
        ("name", "Name", ("name", "название", "nom")),
        ("pos_category", "POS Category", ("pos category", "category", "категория", "catégorie")),
        ("price", "Price", ("price", "цена", "prix")),
        ("uom", "Unit", ("unit", "uom", "единица", "ед.", "unité")),
        ("ref", "Reference", ("reference", "ref", "code", "артикул", "код", "référence")),
        ("description", "Description", ("description", "описание")),
    ],
    "recipes": [
        ("dish", "Dish", ("dish", "блюдо", "plat")),
        ("ingredient", "Ingredient", ("ingredient", "ингредиент", "ingrédient")),
        ("quantity", "Quantity", ("quantity", "qty", "количество", "кол-во", "quantité")),
        ("uom", "Unit", ("unit", "uom", "единица", "ед.", "unité")),
        ("mode", "Type", ("type", "mode", "тип", "вид")),
        ("extra_price", "Extra price", ("extra price", "доплата", "supplément")),
    ],
}
MODE_ALIASES = {
    "required": "required",
    "обязательный": "required",
    "обязательно": "required",
    "obligatoire": "required",
    "removable": "removable",
    "убираемый": "removable",
    "можно убрать": "removable",
    "retirable": "removable",
    "extra": "extra",
    "доп": "extra",
    "дополнительный": "extra",
    "добавка": "extra",
    "supplément": "extra",
}


class CatalogFormatError(ValueError):
    """The file cannot be read as a SmartRestaurant catalog."""


def key(text):
    """Comparison key for names: case-insensitive, collapsed whitespace."""
    return " ".join(str(text or "").split()).casefold()


def split_path(path):
    return [part.strip() for part in str(path or "").split("/") if part.strip()]


def _text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def _number(value, field, row_label, errors, *, required=False, positive=False):
    if value in (None, ""):
        if required:
            errors.append(f"{row_label}: {field} is required")
        return None
    try:
        number = float(str(value).replace(",", ".").replace("\u00a0", "").replace(" ", ""))
    except ValueError:
        errors.append(f"{row_label}: {field} must be a number")
        return None
    if not math.isfinite(number) or number < 0 or (positive and number == 0):
        errors.append(
            f"{row_label}: {field} must be {'greater than 0' if positive else '0 or more'}"
        )
        return None
    return number


def normalize(data):
    """Validate a raw catalog dict. Returns (catalog, file_errors).

    Row-level problems that depend on the database are checked later by the importer;
    here only the structure and types are validated.
    """
    if not isinstance(data, dict):
        raise CatalogFormatError("The file must contain a JSON object")
    if data.get("schema") == LEGACY_INGREDIENTS_SCHEMA:
        data = {"ingredients": data.get("ingredients") or []}
    elif data.get("schema") not in (None, SCHEMA):
        raise CatalogFormatError(f"Unsupported schema {data.get('schema')!r}")
    raw_ingredients = data.get("ingredients") or []
    raw_dishes = data.get("dishes") or []
    if not isinstance(raw_ingredients, list) or not isinstance(raw_dishes, list):
        raise CatalogFormatError('"ingredients" and "dishes" must be lists')
    if len(raw_ingredients) + len(raw_dishes) > MAX_ROWS:
        raise CatalogFormatError(f"At most {MAX_ROWS} rows per file")
    errors = []
    ingredients = []
    for index, row in enumerate(raw_ingredients, 1):
        label = f"Ingredient {index}"
        if not isinstance(row, dict):
            errors.append(f"{label}: must be an object")
            continue
        ingredients.append(
            {
                "name": _text(row.get("name")),
                "category": " / ".join(split_path(row.get("category"))),
                "uom": _text(row.get("uom")),
                "ref": _text(row.get("ref") or row.get("code")),
                "cost": _number(row.get("cost"), "cost", label, errors),
            }
        )
    dishes = []
    for index, row in enumerate(raw_dishes, 1):
        label = f"Dish {index}"
        if not isinstance(row, dict):
            errors.append(f"{label}: must be an object")
            continue
        recipe = []
        for line_index, line in enumerate(row.get("recipe") or [], 1):
            line_label = f"{label}, recipe line {line_index}"
            if not isinstance(line, dict):
                errors.append(f"{line_label}: must be an object")
                continue
            mode = MODE_ALIASES.get(key(line.get("mode") or "required"))
            if not mode:
                errors.append(f"{line_label}: type must be one of {', '.join(MODES)}")
                continue
            recipe.append(
                {
                    "ingredient": _text(line.get("ingredient")),
                    "quantity": _number(
                        line.get("quantity"),
                        "quantity",
                        line_label,
                        errors,
                        required=True,
                        positive=True,
                    ),
                    "uom": _text(line.get("uom")),
                    "mode": mode,
                    "extra_price": _number(
                        line.get("extra_price"), "extra price", line_label, errors
                    )
                    or 0.0,
                }
            )
        dishes.append(
            {
                "name": _text(row.get("name")),
                "pos_category": " / ".join(
                    split_path(row.get("pos_category") or row.get("category"))
                ),
                "price": _number(row.get("price"), "price", label, errors, required=True),
                "uom": _text(row.get("uom")),
                "ref": _text(row.get("ref") or row.get("code")),
                "description": str(row.get("description") or "").strip(),
                "recipe": recipe,
            }
        )
    return {"schema": SCHEMA, "ingredients": ingredients, "dishes": dishes}, errors


# -- JSON -------------------------------------------------------------------------------


def read_json(content):
    try:
        data = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as error:
        raise CatalogFormatError(f"Not a valid JSON file: {error}") from error
    return normalize(data)


def write_json(catalog):
    return json.dumps(catalog, ensure_ascii=False, indent=2).encode("utf-8")


# -- XLSX -------------------------------------------------------------------------------


def _find_sheet(workbook, kind):
    names = SHEETS[kind][1]
    for sheet in workbook.worksheets:
        if key(sheet.title) in names:
            return sheet
    return None


def _header_map(header, kind):
    columns = {}
    for position, title in enumerate(header):
        title_key = key(title)
        for field, _label, aliases in COLUMNS[kind]:
            if title_key in aliases and field not in columns:
                columns[field] = position
                break
    return columns


def _sheet_rows(sheet, kind):
    rows = sheet.iter_rows(values_only=True)
    header = next(rows, None) or ()
    columns = _header_map(header, kind)
    if "name" not in columns and kind != "recipes":
        raise CatalogFormatError(f'Sheet "{sheet.title}": column "Name" not found')
    if kind == "recipes" and not {"dish", "ingredient"} <= set(columns):
        raise CatalogFormatError(f'Sheet "{sheet.title}": columns "Dish" and "Ingredient" required')
    for values in rows:
        if not values or all(v in (None, "") for v in values):
            continue
        yield {
            field: values[position] if position < len(values) else None
            for field, position in columns.items()
        }


def read_xlsx(content):
    import openpyxl  # noqa: PLC0415 — optional dependency, shipped with Odoo

    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as error:  # noqa: BLE001 — any parse failure is a format error
        raise CatalogFormatError(f"Not a valid XLSX file: {error}") from error
    data = {"ingredients": [], "dishes": []}
    sheet = _find_sheet(workbook, "ingredients")
    if sheet:
        data["ingredients"] = list(_sheet_rows(sheet, "ingredients"))
    by_dish = {}
    sheet = _find_sheet(workbook, "dishes")
    if sheet:
        for row in _sheet_rows(sheet, "dishes"):
            row["recipe"] = []
            data["dishes"].append(row)
            by_dish.setdefault(key(row.get("name")), row)
    sheet = _find_sheet(workbook, "recipes")
    errors = []
    if sheet:
        for index, row in enumerate(_sheet_rows(sheet, "recipes"), 2):
            dish = by_dish.get(key(row.get("dish")))
            if dish is None:
                errors.append(
                    f'Recipes row {index}: dish "{_text(row.get("dish"))}" '
                    "is not on the Dishes sheet"
                )
                continue
            dish["recipe"].append(row)
    if not data["ingredients"] and not data["dishes"]:
        raise CatalogFormatError('No "Ingredients" or "Dishes" sheet found')
    catalog, normalize_errors = normalize(data)
    return catalog, errors + normalize_errors


def write_xlsx(catalog):
    import xlsxwriter  # noqa: PLC0415 — shipped with Odoo

    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {"in_memory": True})
    bold = workbook.add_format({"bold": True, "bg_color": "#F2F2F2"})
    sheets = {
        "ingredients": catalog.get("ingredients", []),
        "dishes": catalog.get("dishes", []),
        "recipes": [
            dict(line, dish=dish["name"])
            for dish in catalog.get("dishes", [])
            for line in dish.get("recipe", [])
        ],
    }
    for kind, rows in sheets.items():
        sheet = workbook.add_worksheet(SHEETS[kind][0])
        fields = COLUMNS[kind]
        for col, (_field, label, _aliases) in enumerate(fields):
            sheet.write(0, col, label, bold)
            sheet.set_column(col, col, 28 if col < 2 else 14)
        for row_index, row in enumerate(rows, 1):
            for col, (field, _label, _aliases) in enumerate(fields):
                value = row.get(field)
                if value not in (None, ""):
                    sheet.write(row_index, col, value)
        sheet.freeze_panes(1, 0)
    workbook.close()
    return output.getvalue()


def read_file(filename, content):
    name = (filename or "").lower()
    if name.endswith(".xlsx") or content[:2] == b"PK":
        return read_xlsx(content)
    return read_json(content)
