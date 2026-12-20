import json
import logging

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.catalog_format import CatalogFormatError, key, read_file, split_path

_logger = logging.getLogger(__name__)

DEFAULT_INGREDIENT_CATEGORY = "Ingredients"

# Common unit spellings mapped to the standard Odoo units.
UOM_ALIASES = {
    "uom.product_uom_unit": (
        "units",
        "unit",
        "pcs",
        "pc",
        "шт",
        "шт.",
        "штук",
        "штука",
        "pièce",
        "pièces",
    ),
    "uom.product_uom_kgm": ("kg", "кг", "кг."),
    "uom.product_uom_gram": ("g", "gr", "г", "г.", "гр", "гр."),
    "uom.product_uom_litre": ("l", "л", "л.", "litre", "liter"),
    "uom.product_uom_milliliter": ("ml", "мл", "мл."),
}


class CatalogImport(models.TransientModel):
    _name = "sr.catalog.import"
    _description = "Import Restaurant Catalog"

    file = fields.Binary(required=True)
    filename = fields.Char()
    state = fields.Selection(
        [("upload", "Upload"), ("preview", "Preview"), ("done", "Done")], default="upload"
    )
    update_existing = fields.Boolean(
        "Update existing products",
        default=True,
        help="Apply changed categories, prices, units and recipes to products that already exist. "
        "When off, only new products are created.",
    )
    line_ids = fields.One2many("sr.catalog.import.line", "wizard_id", string="Rows")
    file_errors = fields.Text(readonly=True)
    summary = fields.Char(readonly=True)

    # -- lookups ----------------------------------------------------------------------

    def _langs(self):
        return list(dict.fromkeys([self.env.lang or "en_US", "en_US"]))

    def _find_by_name(self, model, name, domain=()):
        """Records whose name matches in the user's language or in English."""
        found = self.env[model]
        for lang in self._langs():
            found |= (
                self.env[model]
                .with_context(lang=lang, active_test=False)
                .search([("name", "=ilike", name), *domain])
            )
        return found

    def _find_product(self, name, ref):
        Template = self.env["product.template"].with_context(active_test=False)
        if ref:
            found = Template.search([("default_code", "=", ref)])
            if found:
                return found
        return self._find_by_name("product.template", name) if name else Template

    def _find_uom(self, name):
        if not name:
            return self.env["uom.uom"]
        for xmlid, aliases in UOM_ALIASES.items():
            if key(name) in aliases:
                uom = self.env.ref(xmlid, raise_if_not_found=False)
                if uom:
                    return uom
        found = self._find_by_name("uom.uom", name)
        return found if len(found) == 1 else self.env["uom.uom"]

    @api.model
    def _path(self, record):
        parts = []
        while record:
            parts.insert(0, record.name)
            record = record.parent_id
        return " / ".join(parts)

    def _find_category(self, model, path):
        parent = self.env[model]
        for part in split_path(path):
            domain = [("parent_id", "=", parent.id or False)]
            found = self._find_by_name(model, part, domain)
            if len(found) != 1:
                return self.env[model]
            parent = found
        return parent

    def _ensure_category(self, model, path):
        parent = self.env[model]
        for part in split_path(path):
            domain = [("parent_id", "=", parent.id or False)]
            found = self._find_by_name(model, part, domain)[:1]
            parent = found or self.env[model].create({"name": part, "parent_id": parent.id})
        return parent

    # -- current state of a dish recipe -------------------------------------------------

    @api.model
    def _kit_bom(self, template):
        return self.env["mrp.bom"].search(
            [
                ("product_tmpl_id", "=", template.id),
                ("product_id", "=", False),
                ("type", "=", "phantom"),
            ],
            limit=1,
        )

    @api.model
    def _recipe_signature(self, lines):
        return sorted(
            (
                line["product_id"],
                line["mode"],
                round(line["quantity"], 6),
                line["uom_id"],
                round(line.get("extra_price") or 0.0, 4),
            )
            for line in lines
        )

    def _current_recipe(self, template):
        lines = [
            {
                "product_id": line.product_id.id,
                "mode": "removable" if line.sr_removable else "required",
                "quantity": line.product_qty,
                "uom_id": line.uom_id.id,
            }
            for line in self._kit_bom(template).bom_line_ids
        ]
        lines += [
            {
                "product_id": extra.ingredient_id.id,
                "mode": "extra",
                "quantity": extra.quantity,
                "uom_id": extra.uom_id.id,
                "extra_price": extra.extra_price,
            }
            for extra in template.sr_extra_ids
        ]
        return lines

    # -- planning ---------------------------------------------------------------------------

    def action_preview(self):
        self.ensure_one()
        try:
            catalog, file_errors = read_file(self.filename, self.file.content if self.file else b"")
        except CatalogFormatError as error:
            raise UserError(str(error)) from error
        self.line_ids.unlink()
        plan = self._plan(catalog)
        self.write(
            {
                "state": "preview",
                "file_errors": "\n".join(file_errors) or False,
                "line_ids": [(0, 0, row) for row in plan],
            }
        )
        self._update_summary()
        return self._reopen()

    def _plan(self, catalog):
        rows = []
        file_ingredients = {}
        seen = set()
        for index, item in enumerate(catalog["ingredients"]):
            row = self._plan_ingredient(item, seen)
            row["sequence"] = index
            rows.append(row)
            if row["status"] != "error":
                file_ingredients[key(item["name"])] = row
                if item["ref"]:
                    file_ingredients["ref:" + item["ref"]] = row
        seen = set()
        for index, dish in enumerate(catalog["dishes"]):
            row = self._plan_dish(dish, seen, file_ingredients)
            row["sequence"] = 10000 + index
            rows.append(row)
        return rows

    def _row(self, kind, item, **values):
        row = {
            "kind": kind,
            "name": item["name"],
            "ref": item.get("ref") or False,
            "uom": item.get("uom") or False,
            "data": json.dumps(item, ensure_ascii=False),
            "status": "create",
            "to_apply": True,
        }
        row.update(values)
        return row

    def _finish(self, row, errors, changes, existing):
        if errors:
            row.update(status="error", error="\n".join(errors), to_apply=False)
        elif existing:
            row["product_tmpl_id"] = existing.id
            if changes:
                row.update(
                    status="update", changes="\n".join(changes), to_apply=self.update_existing
                )
            else:
                row.update(status="unchanged", to_apply=False)
        return row

    def _plan_ingredient(self, item, seen):
        row = self._row("ingredient", item, category=item["category"] or False, price=item["cost"])
        errors, changes = [], []
        name_key = key(item["name"])
        if not name_key:
            errors.append("Name is empty")
        elif name_key in seen:
            errors.append("Duplicate name in the file")
        seen.add(name_key)
        uom = self._find_uom(item["uom"])
        if not item["uom"]:
            errors.append("Unit is required for ingredients")
        elif not uom:
            errors.append(f'Unknown unit "{item["uom"]}"')
        existing = self._find_product(item["name"], item["ref"]) if name_key else None
        if existing and len(existing) > 1:
            errors.append("Several products match; give a unique Reference")
            existing = None
        if existing and existing.available_in_pos and not existing.sr_is_ingredient:
            errors.append("A dish with this name already exists")
            existing = None
        if existing and not errors:
            category = item["category"]
            if category and key(self._path(existing.categ_id)) != key(category):
                changes.append(f"Category: {self._path(existing.categ_id)} → {category}")
            if uom and existing.uom_id != uom:
                if self.env["stock.move"].search_count(
                    [("product_id.product_tmpl_id", "=", existing.id)], limit=1
                ):
                    errors.append("Unit cannot change: the product already has stock moves")
                else:
                    changes.append(f"Unit: {existing.uom_id.name} → {uom.name}")
            if item["cost"] is not None and round(existing.standard_price - item["cost"], 4):
                changes.append(f"Cost: {existing.standard_price} → {item['cost']}")
            if item["ref"] and existing.default_code != item["ref"]:
                changes.append(f"Reference: {existing.default_code or '—'} → {item['ref']}")
            if not existing.sr_is_ingredient:
                changes.append("Mark as ingredient")
        row["resolved_uom_id"] = uom.id if uom else False
        return self._finish(row, errors, changes, existing)

    def _resolve_ingredient(self, line, file_ingredients):
        """Return (product.template, uom of the ingredient, error)."""
        ref_row = file_ingredients.get(key(line["ingredient"])) or file_ingredients.get(
            "ref:" + line["ingredient"]
        )
        if ref_row:
            uom = self.env["uom.uom"].browse(ref_row["resolved_uom_id"])
            existing = self.env["product.template"].browse(ref_row.get("product_tmpl_id") or [])
            return existing, uom, None
        found = self._find_product(line["ingredient"], line["ingredient"]).filtered(
            "sr_is_ingredient"
        )
        if not found:
            return (
                None,
                None,
                f'Ingredient "{line["ingredient"]}" not found (add it to the Ingredients list)',
            )
        if len(found) > 1:
            return None, None, f'Ingredient "{line["ingredient"]}" is ambiguous'
        return found, found.uom_id, None

    def _plan_dish(self, item, seen, file_ingredients):
        row = self._row(
            "dish",
            item,
            category=item["pos_category"] or False,
            price=item["price"],
            recipe_summary=", ".join(
                f"{line['ingredient']} {line['quantity']:g}"
                + (f" {line['uom']}" if line["uom"] else "")
                + ("" if line["mode"] == "required" else f" ({line['mode']})")
                for line in item["recipe"]
            )
            or False,
        )
        errors, changes = [], []
        name_key = key(item["name"])
        if not name_key:
            errors.append("Name is empty")
        elif name_key in seen:
            errors.append("Duplicate name in the file")
        seen.add(name_key)
        if item["price"] is None:
            errors.append("Price is required")
        uom = self._find_uom(item["uom"]) if item["uom"] else self.env.ref("uom.product_uom_unit")
        if not uom:
            errors.append(f'Unknown unit "{item["uom"]}"')
        recipe, used = [], set()
        for line in item["recipe"]:
            product, ing_uom, error = self._resolve_ingredient(line, file_ingredients)
            if error:
                errors.append(error)
                continue
            line_uom = self._find_uom(line["uom"]) if line["uom"] else ing_uom
            if not line_uom:
                errors.append(f'Unknown unit "{line["uom"]}" for {line["ingredient"]}')
                continue
            if ing_uom and not line_uom._has_common_reference(ing_uom):
                errors.append(
                    f"{line['ingredient']}: unit {line_uom.name} does not fit {ing_uom.name}"
                )
                continue
            marker = (key(line["ingredient"]), line["mode"] == "extra")
            if marker in used:
                errors.append(f"{line['ingredient']} appears twice in the recipe")
            used.add(marker)
            recipe.append(
                {
                    "product_id": product.product_variant_id.id if product else False,
                    "ingredient": line["ingredient"],
                    "mode": line["mode"],
                    "quantity": line["quantity"],
                    "uom_id": line_uom.id,
                    "extra_price": line["extra_price"] if line["mode"] == "extra" else 0.0,
                }
            )
        existing = self._find_product(item["name"], item["ref"]) if name_key else None
        if existing and len(existing) > 1:
            errors.append("Several products match; give a unique Reference")
            existing = None
        if existing and existing.sr_is_ingredient:
            errors.append("An ingredient with this name already exists")
            existing = None
        if existing and not errors:
            current_category = self._path(existing.pos_categ_ids[:1])
            if item["pos_category"] and key(current_category) != key(item["pos_category"]):
                changes.append(f"POS category: {current_category or '—'} → {item['pos_category']}")
            if round(existing.list_price - item["price"], 4):
                changes.append(f"Price: {existing.list_price} → {item['price']}")
            if item["uom"] and existing.uom_id != uom:
                changes.append(f"Unit: {existing.uom_id.name} → {uom.name}")
            if item["ref"] and existing.default_code != item["ref"]:
                changes.append(f"Reference: {existing.default_code or '—'} → {item['ref']}")
            if item["description"] and (existing.description_sale or "") != item["description"]:
                changes.append("Description")
            if not existing.available_in_pos:
                changes.append("Make available in POS")
            if recipe and all(line["product_id"] for line in recipe):
                if self._recipe_signature(recipe) != self._recipe_signature(
                    self._current_recipe(existing)
                ):
                    changes.append("Recipe")
            elif recipe:
                changes.append("Recipe")
        row["recipe_data"] = json.dumps(recipe, ensure_ascii=False) if recipe else False
        row["resolved_uom_id"] = uom.id if uom else False
        return self._finish(row, errors, changes, existing)

    # -- apply ------------------------------------------------------------------------------

    def action_apply(self):
        self.ensure_one()
        if self.state != "preview":
            raise UserError(self.env._("Preview the file first."))
        created = {}
        for line in self.line_ids.filtered("to_apply").sorted(
            lambda rec: (rec.kind != "ingredient", rec.sequence)
        ):
            try:
                with self.env.cr.savepoint():
                    template = line._apply(created)
                if line.kind == "ingredient":
                    created[key(line.name)] = template
                    if line.ref:
                        created["ref:" + line.ref] = template
                line.write({"result": "done", "product_tmpl_id": template.id})
            except Exception as error:  # noqa: BLE001 — reported on the row, other rows continue
                _logger.info("Catalog import row %s failed: %s", line.name, error)
                line.write({"result": "failed", "error": str(error)})
        self.state = "done"
        self._update_summary()
        return self._reopen()

    def action_back(self):
        self.ensure_one()
        self.line_ids.unlink()
        self.write({"state": "upload", "file_errors": False, "summary": False})
        return self._reopen()

    def _update_summary(self):
        lines = self.line_ids
        counts = {
            status: len(lines.filtered(lambda rec, s=status: rec.status == s))
            for status in ("create", "update", "unchanged", "error")
        }
        text = self.env._(
            "%(create)s new, %(update)s changed, %(unchanged)s unchanged, %(error)s with errors",
            **counts,
        )
        if self.state == "done":
            done = len(lines.filtered(lambda rec: rec.result == "done"))
            failed = len(lines.filtered(lambda rec: rec.result == "failed"))
            text = (
                self.env._("Applied: %(done)s, failed: %(failed)s. ", done=done, failed=failed)
                + text
            )
        self.summary = text

    def _reopen(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "name": self.env._("Import catalog"),
        }


class CatalogImportLine(models.TransientModel):
    _name = "sr.catalog.import.line"
    _description = "Import Restaurant Catalog Row"
    _order = "sequence, id"

    wizard_id = fields.Many2one("sr.catalog.import", required=True, ondelete="cascade")
    sequence = fields.Integer()
    kind = fields.Selection([("ingredient", "Ingredient"), ("dish", "Dish")], required=True)
    name = fields.Char()
    ref = fields.Char("Reference")
    category = fields.Char()
    uom = fields.Char("Unit")
    price = fields.Float("Price / Cost")
    recipe_summary = fields.Char("Recipe")
    status = fields.Selection(
        [("create", "New"), ("update", "Changed"), ("unchanged", "Unchanged"), ("error", "Error")]
    )
    changes = fields.Text()
    error = fields.Text()
    to_apply = fields.Boolean("Apply")
    result = fields.Selection([("done", "Done"), ("failed", "Failed")])
    product_tmpl_id = fields.Many2one("product.template", "Product")
    data = fields.Text()
    recipe_data = fields.Text()
    resolved_uom_id = fields.Many2one("uom.uom")

    def _apply(self, created):
        self.ensure_one()
        item = json.loads(self.data)
        wizard = self.wizard_id
        template = self.product_tmpl_id
        if self.kind == "ingredient":
            values = {"sr_is_ingredient": True, "uom_id": self.resolved_uom_id.id}
            if item["category"] or not template:
                values["categ_id"] = wizard._ensure_category(
                    "product.category", item["category"] or DEFAULT_INGREDIENT_CATEGORY
                ).id
            if item["cost"] is not None:
                values["standard_price"] = item["cost"]
            if item["ref"]:
                values["default_code"] = item["ref"]
            if template:
                template.write(values)
                return template
            values.update(
                name=item["name"],
                type="consu",
                is_storable=True,
                sale_ok=False,
                purchase_ok=True,
                available_in_pos=False,
            )
            return self.env["product.template"].create(values)

        values = {
            "list_price": item["price"],
            "available_in_pos": True,
            "sale_ok": True,
            "uom_id": self.resolved_uom_id.id,
        }
        if item["pos_category"]:
            values["pos_categ_ids"] = [
                (6, 0, wizard._ensure_category("pos.category", item["pos_category"]).ids)
            ]
        if item["ref"]:
            values["default_code"] = item["ref"]
        if item["description"]:
            values["description_sale"] = item["description"]
        if template:
            template.write(values)
        else:
            values.update(name=item["name"], type="consu", is_storable=False)
            template = self.env["product.template"].create(values)
        if self.recipe_data:
            self._apply_recipe(template, json.loads(self.recipe_data), created)
        return template

    def _apply_recipe(self, template, recipe, created):
        for line in recipe:
            if not line["product_id"]:
                product = created.get(key(line["ingredient"])) or created.get(
                    "ref:" + line["ingredient"]
                )
                if not product:
                    raise UserError(self.env._("Ingredient %s was not created", line["ingredient"]))
                line["product_id"] = product.product_variant_id.id
        base = [line for line in recipe if line["mode"] != "extra"]
        extras = [line for line in recipe if line["mode"] == "extra"]
        bom = self.wizard_id._kit_bom(template)
        bom_lines = [(5, 0, 0)] + [
            (
                0,
                0,
                {
                    "product_id": line["product_id"],
                    "product_qty": line["quantity"],
                    "uom_id": line["uom_id"],
                    "sr_removable": line["mode"] == "removable",
                    "sequence": index,
                },
            )
            for index, line in enumerate(base)
        ]
        if base and bom:
            bom.write({"bom_line_ids": bom_lines})
        elif base:
            self.env["mrp.bom"].create(
                {
                    "product_tmpl_id": template.id,
                    "type": "phantom",
                    "product_qty": 1.0,
                    "uom_id": template.uom_id.id,
                    "bom_line_ids": bom_lines[1:],
                }
            )
        elif bom:
            bom.unlink()
        template.sr_extra_ids = [(5, 0, 0)] + [
            (
                0,
                0,
                {
                    "ingredient_id": line["product_id"],
                    "quantity": line["quantity"],
                    "uom_id": line["uom_id"],
                    "extra_price": line["extra_price"],
                    "sequence": index,
                },
            )
            for index, line in enumerate(extras)
        ]
