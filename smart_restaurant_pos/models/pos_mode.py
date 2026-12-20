"""SmartRestaurant mode of the POS: big photo tiles and language flags.

The flags switch the names of dishes, categories and modifiers on the cashier's
screen without reloading: the translations are loaded with the POS data as a JSON
text field ``sr_name_i18n`` ({lang code: name}). Order lines, receipts and
kitchen tickets keep the cashier's language (see static/src/sr_language.js).
"""

import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .order_types import apply_order_types, order_types_enabled


def names_by_lang(records, field_name):
    """{record id: {lang: name}} for every installed language."""
    langs = {code for code, _name in records.env["res.lang"].get_installed()} | {"en_US"}
    result = {record.id: {} for record in records}
    for lang in langs:
        for record in records.with_context(lang=lang):
            result[record.id][lang] = record[field_name] or ""
    return result


def without_cache(model_name, local_data, config):
    """The POS keeps records in its local cache and reloads only those changed since.
    Names depend on the language and on sr_name_i18n, which do not change
    write_date, so in SmartRestaurant mode these models are always sent in full."""
    if config.sr_mode and local_data.get("records", {}).get(model_name):
        records = dict(local_data["records"])
        records.pop(model_name)
        return {**local_data, "records": records}
    return local_data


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

    @api.model
    def _read_pos_data_from_metadata(self, server_data, local_data, config_id):
        local_data = without_cache(self._name, local_data, config_id)
        return super()._read_pos_data_from_metadata(server_data, local_data, config_id)


class ProductProduct(models.Model):
    _inherit = "product.product"

    @api.model
    def _read_pos_data_from_metadata(self, server_data, local_data, config_id):
        local_data = without_cache(self._name, local_data, config_id)
        return super()._read_pos_data_from_metadata(server_data, local_data, config_id)


class PosCategory(models.Model):
    _name = "pos.category"
    _inherit = ["pos.category", "sr.name.i18n.mixin"]

    @api.model
    def _load_pos_data_fields(self, config):
        return self._sr_with_i18n(super()._load_pos_data_fields(config), config)

    @api.model
    def _read_pos_data_from_metadata(self, server_data, local_data, config_id):
        local_data = without_cache(self._name, local_data, config_id)
        return super()._read_pos_data_from_metadata(server_data, local_data, config_id)


class ProductAttribute(models.Model):
    _name = "product.attribute"
    _inherit = ["product.attribute", "sr.name.i18n.mixin"]

    @api.model
    def _load_pos_data_fields(self, config):
        return self._sr_with_i18n(super()._load_pos_data_fields(config), config)

    @api.model
    def _read_pos_data_from_metadata(self, server_data, local_data, config_id):
        local_data = without_cache(self._name, local_data, config_id)
        return super()._read_pos_data_from_metadata(server_data, local_data, config_id)


class ProductTemplateAttributeValue(models.Model):
    _name = "product.template.attribute.value"
    _inherit = ["product.template.attribute.value", "sr.name.i18n.mixin"]

    _sr_i18n_path = "product_attribute_value_id"

    @api.model
    def _load_pos_data_fields(self, config):
        return self._sr_with_i18n(super()._load_pos_data_fields(config), config)

    @api.model
    def _read_pos_data_from_metadata(self, server_data, local_data, config_id):
        local_data = without_cache(self._name, local_data, config_id)
        return super()._read_pos_data_from_metadata(server_data, local_data, config_id)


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
        configs = super().create(vals_list)
        # Setting "Order types: eat here / takeaway" (order_types.py).
        if order_types_enabled(self.env):
            apply_order_types(configs, True)
        return configs

    def write(self, vals):
        if vals.get("sr_mode"):
            vals = {"show_product_images": True, "show_category_images": True, **vals}
        return super().write(vals)


class ResUsers(models.Model):
    _inherit = "res.users"

    def sr_set_pos_language(self, code):
        """Language flag of the POS: change the language of the current user."""
        self.ensure_one()
        if self != self.env.user:
            raise AccessError(self.env._("You can only change your own language."))
        lang = self.env["res.lang"]._lang_get(code)
        if not lang or not lang.active:
            raise UserError(self.env._("Language %s is not active.", code))
        self.sudo().lang = lang.code
        return True
