"""Dish modifiers for the POS, built from the recipes of the catalog.

Odoo's own product attributes do the work in the POS, on receipts, kitchen tickets
and the self-order kiosk: two multi-checkbox attributes without variants,
"Without" and "Extras". Their values are linked to ingredients (one value per
ingredient, names copied in every language) and every dish gets attribute lines
for the ingredients of its recipe marked Removable and for its paid extras.
Attribute lines of other attributes are never touched.
"""

from odoo import api, fields, models

WITHOUT = "smart_restaurant_pos.attribute_without"
EXTRAS = "smart_restaurant_pos.attribute_extras"


class ProductAttributeValue(models.Model):
    _inherit = "product.attribute.value"

    sr_ingredient_id = fields.Many2one(
        "product.template",
        "Ingredient",
        index="btree_not_null",
        ondelete="set null",
        help="SmartRestaurant keeps the name of this value equal to the ingredient name.",
    )

    _sr_ingredient_unique = models.Constraint(
        "unique (attribute_id, sr_ingredient_id)",
        "An ingredient can only have one value per attribute.",
    )

    def _sr_copy_ingredient_name(self):
        """Copy the ingredient name in every installed language.

        en_US is always written together with the other languages: Odoo 20 sets
        en_US to the new text when a record that only has en_US gets its first
        translation.
        """
        langs = {code for code, _name in self.env["res.lang"].get_installed()} | {"en_US"}
        without = self.env.ref(WITHOUT, raise_if_not_found=False)
        for value in self.filtered("sr_ingredient_id"):
            ingredient = value.sr_ingredient_id
            wanted = {
                lang: value._sr_label(ingredient.with_context(lang=lang).name, lang, without)
                for lang in langs
            }
            current = {lang: value.with_context(lang=lang).name for lang in wanted}
            if current != wanted:
                value.update_field_translations("name", wanted)

    def _sr_label(self, name, lang, without):
        """Value names say what they do, also on receipts and kitchen tickets where
        Odoo lists the values without their attribute: "Without Onion", "+ Cheese"."""
        if self.attribute_id == without:
            return f"{without.with_context(lang=lang).name} {name}"
        return f"+ {name}"


class ProductAttribute(models.Model):
    _inherit = "product.attribute"

    def write(self, vals):
        result = super().write(vals)
        if "name" in vals:
            self._sr_refresh_value_names()
        return result

    def _update_field_translations(self, field_name, translations, *args, **kwargs):
        result = super()._update_field_translations(field_name, translations, *args, **kwargs)
        if field_name == "name":
            self._sr_refresh_value_names()
        return result

    def _sr_refresh_value_names(self):
        self.env["product.attribute.value"].sudo().search(
            [("attribute_id", "in", self.ids), ("sr_ingredient_id", "!=", False)]
        )._sr_copy_ingredient_name()


class ProductTemplate(models.Model):
    _inherit = "product.template"

    # -- what a dish should offer -------------------------------------------------

    def _sr_kit_bom(self):
        self.ensure_one()
        return self.env["mrp.bom"].search(
            [
                ("product_tmpl_id", "=", self.id),
                ("product_id", "=", False),
                ("type", "=", "phantom"),
            ],
            limit=1,
        )

    def _sr_wanted_modifiers(self):
        """Return ({ingredient template: 0.0} for Without, {ingredient template: price}
        for Extras), ordered like the recipe and the extras."""
        self.ensure_one()
        without, extras = {}, {}
        if not self.sr_is_ingredient:
            bom = self._sr_kit_bom()
            for line in bom.bom_line_ids.sorted(lambda rec: (rec.sequence, rec.id)):
                if line.sr_removable and line.product_id:
                    without.setdefault(line.product_id.product_tmpl_id, 0.0)
            for extra in self.sr_extra_ids:
                if extra.ingredient_id:
                    extras.setdefault(extra.ingredient_id.product_tmpl_id, extra.extra_price)
        return without, extras

    # -- sync ---------------------------------------------------------------------

    @api.model
    def _sr_modifier_attributes(self):
        return (
            self.env.ref(WITHOUT, raise_if_not_found=False),
            self.env.ref(EXTRAS, raise_if_not_found=False),
        )

    @api.model
    def _sr_value_for(self, attribute, ingredient):
        Value = self.env["product.attribute.value"].sudo()
        value = Value.search(
            [("attribute_id", "=", attribute.id), ("sr_ingredient_id", "=", ingredient.id)],
            limit=1,
        )
        if not value:
            value = Value.with_context(lang="en_US").create(
                {
                    "attribute_id": attribute.id,
                    "sr_ingredient_id": ingredient.id,
                    "name": ingredient.with_context(lang="en_US").name or "?",
                }
            )
            value._sr_copy_ingredient_name()
        return value

    def _sr_sync_modifiers(self):
        """Bring the Without/Extras attribute lines of these dishes in line with
        their recipes and extras."""
        without_attr, extras_attr = self._sr_modifier_attributes()
        if not without_attr or not extras_attr:
            return
        for dish in self.with_context(sr_modifiers_sync=True).exists():
            without, extras = dish._sr_wanted_modifiers()
            for attribute, wanted in ((without_attr, without), (extras_attr, extras)):
                dish._sr_sync_attribute_line(attribute, wanted)

    def _sr_sync_attribute_line(self, attribute, wanted):
        self.ensure_one()
        line = self.attribute_line_ids.filtered(lambda rec: rec.attribute_id == attribute)
        if not wanted:
            if line:
                self.sudo().write({"attribute_line_ids": [(2, line.id)]})
            return
        values = self.env["product.attribute.value"]
        for ingredient in wanted:
            values |= self._sr_value_for(attribute, ingredient)
        if line:
            if line.value_ids != values:
                line.sudo().value_ids = [(6, 0, values.ids)]
        else:
            self.sudo().write(
                {
                    "attribute_line_ids": [
                        (0, 0, {"attribute_id": attribute.id, "value_ids": [(6, 0, values.ids)]})
                    ]
                }
            )
            line = self.attribute_line_ids.filtered(lambda rec: rec.attribute_id == attribute)
        for ptav in line.product_template_value_ids:
            price = wanted.get(ptav.product_attribute_value_id.sr_ingredient_id, 0.0)
            if ptav.price_extra != price:
                ptav.sudo().price_extra = price

    @api.model
    def _sr_sync_all_modifiers(self):
        """Rebuild the modifiers of every dish; return the number of dishes checked."""
        boms = self.env["mrp.bom"].search([("type", "=", "phantom"), ("product_id", "=", False)])
        dishes = boms.product_tmpl_id
        dishes |= (
            self.env["sr.dish.extra"].search([("product_tmpl_id", "!=", False)]).product_tmpl_id
        )
        attributes = self.env["product.attribute"].browse(
            [attribute.id for attribute in self._sr_modifier_attributes() if attribute]
        )
        dishes |= (
            self.env["product.template.attribute.line"]
            .search([("attribute_id", "in", attributes.ids)])
            .product_tmpl_id
        )
        dishes._sr_sync_modifiers()
        self.env["product.attribute.value"].sudo().search(
            [("sr_ingredient_id", "!=", False)]
        )._sr_copy_ingredient_name()
        return len(dishes)

    # -- triggers -----------------------------------------------------------------

    def write(self, vals):
        result = super().write(vals)
        if "name" in vals and not self.env.context.get("sr_modifiers_sync"):
            self._sr_refresh_modifier_names()
        return result

    def _update_field_translations(self, field_name, translations, *args, **kwargs):
        result = super()._update_field_translations(field_name, translations, *args, **kwargs)
        if field_name == "name":
            self._sr_refresh_modifier_names()
        return result

    def _sr_refresh_modifier_names(self):
        values = (
            self.env["product.attribute.value"]
            .sudo()
            .search([("sr_ingredient_id", "in", self.ids)])
        )
        values._sr_copy_ingredient_name()


class MrpBom(models.Model):
    _inherit = "mrp.bom"

    @api.model_create_multi
    def create(self, vals_list):
        boms = super().create(vals_list)
        boms.product_tmpl_id._sr_sync_modifiers()
        return boms

    def write(self, vals):
        dishes = self.product_tmpl_id
        result = super().write(vals)
        if {"type", "product_tmpl_id", "product_id", "active", "bom_line_ids"} & set(vals):
            (dishes | self.product_tmpl_id)._sr_sync_modifiers()
        return result

    def unlink(self):
        dishes = self.product_tmpl_id
        result = super().unlink()
        dishes._sr_sync_modifiers()
        return result


class MrpBomLine(models.Model):
    _inherit = "mrp.bom.line"

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        if not self.env.context.get("sr_modifiers_sync"):
            lines.bom_id.product_tmpl_id._sr_sync_modifiers()
        return lines

    def write(self, vals):
        dishes = self.bom_id.product_tmpl_id
        result = super().write(vals)
        if {"sr_removable", "product_id", "bom_id", "sequence"} & set(vals):
            (dishes | self.bom_id.product_tmpl_id)._sr_sync_modifiers()
        return result

    def unlink(self):
        dishes = self.bom_id.product_tmpl_id
        result = super().unlink()
        dishes._sr_sync_modifiers()
        return result


class DishExtra(models.Model):
    _inherit = "sr.dish.extra"

    @api.model_create_multi
    def create(self, vals_list):
        extras = super().create(vals_list)
        extras.product_tmpl_id._sr_sync_modifiers()
        return extras

    def write(self, vals):
        dishes = self.product_tmpl_id
        result = super().write(vals)
        (dishes | self.product_tmpl_id)._sr_sync_modifiers()
        return result

    def unlink(self):
        dishes = self.product_tmpl_id
        result = super().unlink()
        dishes._sr_sync_modifiers()
        return result
