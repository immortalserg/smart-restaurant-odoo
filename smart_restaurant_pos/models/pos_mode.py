"""SmartRestaurant mode of the POS: big photo tiles and language flags.

The flags switch the names of dishes, categories and modifiers on the cashier's
screen without reloading: the translations are loaded with the POS data as a JSON
text field ``sr_name_i18n`` ({lang code: name}). Order lines, receipts and
kitchen tickets keep the cashier's language (see static/src/sr_language.js).
"""

import json

from odoo import api, fields, models


def names_by_lang(records, field_name):
    """{record id: {lang: name}} for every installed language."""
    langs = {code for code, _name in records.env["res.lang"].get_installed()} | {"en_US"}
    result = {record.id: {} for record in records}
    for lang in langs:
        for record in records.with_context(lang=lang):
            result[record.id][lang] = record[field_name] or ""
    return result


class SrNameI18nMixin(models.AbstractModel):
    _name = "sr.name.i18n.mixin"
    _description = "Names in every language for the POS language flags"

    sr_name_i18n = fields.Text(compute="_compute_sr_name_i18n")

    _sr_i18n_path = ""  # "" for the record itself, else a many2one field name

    def _compute_sr_name_i18n(self):
        path = self._sr_i18n_path
        source = self.mapped(path) if path else self
        names = names_by_lang(source, "name")
        for record in self:
            src = record[path] if path else record
            record.sr_name_i18n = json.dumps(names.get(src.id, {}), ensure_ascii=False)

    @api.model
    def _sr_with_i18n(self, result, config):
        # an empty list means "every field" and already includes it
        if result and config.sr_mode and "sr_name_i18n" not in result:
            result = [*result, "sr_name_i18n"]
        return result


class ProductTemplate(models.Model):
    _name = "product.template"
    _inherit = ["product.template", "sr.name.i18n.mixin"]

    @api.model
    def _load_pos_data_fields(self, config):
        return self._sr_with_i18n(super()._load_pos_data_fields(config), config)


class PosCategory(models.Model):
    _name = "pos.category"
    _inherit = ["pos.category", "sr.name.i18n.mixin"]

    @api.model
    def _load_pos_data_fields(self, config):
        return self._sr_with_i18n(super()._load_pos_data_fields(config), config)


class ProductAttribute(models.Model):
    _name = "product.attribute"
    _inherit = ["product.attribute", "sr.name.i18n.mixin"]

    @api.model
    def _load_pos_data_fields(self, config):
        return self._sr_with_i18n(super()._load_pos_data_fields(config), config)


class ProductTemplateAttributeValue(models.Model):
    _name = "product.template.attribute.value"
    _inherit = ["product.template.attribute.value", "sr.name.i18n.mixin"]

    _sr_i18n_path = "product_attribute_value_id"

    @api.model
    def _load_pos_data_fields(self, config):
        return self._sr_with_i18n(super()._load_pos_data_fields(config), config)


class PosConfig(models.Model):
    _inherit = "pos.config"

    sr_mode = fields.Boolean(
        "SmartRestaurant mode",
        help="Big photo tiles and language flags that switch dish, category and "
        "modifier names on the cashier's screen.",
    )
    sr_language_ids = fields.Many2many(
        "res.lang",
        "sr_pos_config_lang_rel",
        "config_id",
        "lang_id",
        string="Language flags",
        domain=[("active", "=", True)],
        help="Languages offered by the flags. Empty: all active languages.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("sr_mode"):
                vals.setdefault("show_product_images", True)
                vals.setdefault("show_category_images", True)
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("sr_mode"):
            vals = {"show_product_images": True, "show_category_images": True, **vals}
        return super().write(vals)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_sr_mode = fields.Boolean(related="pos_config_id.sr_mode", readonly=False)
    pos_sr_language_ids = fields.Many2many(
        related="pos_config_id.sr_language_ids", readonly=False
    )
