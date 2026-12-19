from odoo import fields, models
from odoo.tools import BinaryBytes

from ..models.catalog_format import SCHEMA, write_json, write_xlsx


class CatalogExport(models.TransientModel):
    _name = "sr.catalog.export"
    _description = "Export Restaurant Catalog"

    file_format = fields.Selection(
        [("xlsx", "Excel (XLSX)"), ("json", "JSON")], "Format", default="xlsx", required=True
    )
    include_ingredients = fields.Boolean("Ingredients", default=True)
    include_dishes = fields.Boolean("Dishes with recipes", default=True)
    file = fields.Binary(readonly=True)
    filename = fields.Char()

    def _catalog(self):
        Importer = self.env["sr.catalog.import"]
        Template = self.env["product.template"]
        catalog = {"schema": SCHEMA, "ingredients": [], "dishes": []}
        if self.include_ingredients:
            for product in Template.search([("sr_is_ingredient", "=", True)], order="name"):
                catalog["ingredients"].append(
                    {
                        "name": product.name,
                        "category": Importer._path(product.categ_id),
                        "uom": product.uom_id.name,
                        "ref": product.default_code or "",
                        "cost": product.standard_price,
                    }
                )
        if self.include_dishes:
            dishes = Template.search(
                [("available_in_pos", "=", True), ("sr_is_ingredient", "=", False)], order="name"
            )
            for dish in dishes:
                recipe = []
                for line in Importer._kit_bom(dish).bom_line_ids:
                    recipe.append(
                        {
                            "ingredient": line.product_id.product_tmpl_id.name,
                            "quantity": line.product_qty,
                            "uom": line.uom_id.name,
                            "mode": "removable" if line.sr_removable else "required",
                            "extra_price": 0.0,
                        }
                    )
                for extra in dish.sr_extra_ids:
                    recipe.append(
                        {
                            "ingredient": extra.ingredient_id.product_tmpl_id.name,
                            "quantity": extra.quantity,
                            "uom": extra.uom_id.name,
                            "mode": "extra",
                            "extra_price": extra.extra_price,
                        }
                    )
                catalog["dishes"].append(
                    {
                        "name": dish.name,
                        "pos_category": Importer._path(dish.pos_categ_ids[:1]),
                        "price": dish.list_price,
                        "uom": dish.uom_id.name,
                        "ref": dish.default_code or "",
                        "description": dish.description_sale or "",
                        "recipe": recipe,
                    }
                )
        return catalog

    def action_export(self):
        self.ensure_one()
        catalog = self._catalog()
        if self.file_format == "xlsx":
            content, extension = write_xlsx(catalog), "xlsx"
        else:
            content, extension = write_json(catalog), "json"
        filename = f"smartrestaurant_catalog.{extension}"
        self.write({"file": BinaryBytes(content, filename=filename), "filename": filename})
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{self._name}/{self.id}/file/{self.filename}?download=true",
            "target": "self",
        }
