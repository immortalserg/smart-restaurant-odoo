import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPosMode(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env["res.lang"]._activate_lang("fr_FR")
        cls.category = cls.env["pos.category"].create({"name": "Drinks"})
        cls.category.update_field_translations("name", {"en_US": "Drinks", "fr_FR": "Boissons"})
        cls.dish = cls.env["product.template"].create(
            {"name": "Lemonade", "available_in_pos": True, "pos_categ_ids": [cls.category.id]}
        )
        cls.dish.update_field_translations("name", {"en_US": "Lemonade", "fr_FR": "Limonade"})
        cls.attribute = cls.env["product.attribute"].create(
            {
                "name": "Ice",
                "create_variant": "no_variant",
                "value_ids": [(0, 0, {"name": "No ice"})],
            }
        )
        cls.attribute.value_ids.update_field_translations(
            "name", {"en_US": "No ice", "fr_FR": "Sans glaçons"}
        )
        cls.dish.write(
            {
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": cls.attribute.id,
                            "value_ids": [(6, 0, cls.attribute.value_ids.ids)],
                        },
                    )
                ]
            }
        )
        cls.config = cls.env["pos.config"].create({"name": "SR test"})

    def test_names_in_every_language(self):
        self.assertEqual(
            json.loads(self.dish.sr_name_i18n), {"en_US": "Lemonade", "fr_FR": "Limonade"}
        )
        self.assertEqual(json.loads(self.category.sr_name_i18n)["fr_FR"], "Boissons")
        ptav = self.dish.attribute_line_ids.product_template_value_ids
        self.assertEqual(json.loads(ptav.sr_name_i18n)["fr_FR"], "Sans glaçons")

    def test_names_loaded_only_in_sr_mode(self):
        Template = self.env["product.template"]
        self.assertNotIn("sr_name_i18n", Template._load_pos_data_fields(self.config))
        self.config.sr_mode = True
        for model in ("product.template", "pos.category", "product.attribute"):
            fields = self.env[model]._load_pos_data_fields(self.config)
            self.assertTrue(not fields or "sr_name_i18n" in fields, model)

    def test_mode_turns_on_pictures(self):
        self.config.write({"show_product_images": False, "show_category_images": False})
        self.config.sr_mode = True
        self.assertTrue(self.config.show_product_images)
        self.assertTrue(self.config.show_category_images)
        config = self.env["pos.config"].create(
            {"name": "SR test 2", "sr_mode": True, "show_product_images": False}
        )
        self.assertFalse(config.show_product_images, "an explicit choice is kept")

    def test_settings_fields(self):
        french = self.env["res.lang"]._lang_get("fr_FR")
        settings = self.env["res.config.settings"].create(
            {
                "pos_config_id": self.config.id,
                "pos_sr_mode": True,
                "pos_sr_language_ids": [(6, 0, french.ids)],
            }
        )
        settings.execute()
        self.assertTrue(self.config.sr_mode)
        self.assertEqual(self.config.sr_language_ids, french)

    def test_flag_changes_own_language_only(self):
        user = self.env["res.users"].create(
            {"name": "Cashier", "login": "sr_cashier", "lang": "en_US"}
        )
        user.with_user(user).sr_set_pos_language("fr_FR")
        self.assertEqual(user.lang, "fr_FR")
        other = self.env["res.users"].create({"name": "Other", "login": "sr_other"})
        with self.assertRaises(AccessError):
            other.with_user(user).sr_set_pos_language("fr_FR")
        with self.assertRaises(UserError):
            user.with_user(user).sr_set_pos_language("xx_XX")

    def test_cached_records_sent_again_in_sr_mode(self):
        Template = self.env["product.template"]
        server_data = {"records": self.dish, "fields": [], "relations": {}}
        stamp = int(self.dish.write_date.timestamp()) + 3600
        local = {"records": {"product.template": {str(self.dish.id): stamp}}}
        result = Template._read_pos_data_from_metadata(dict(server_data), local, self.config)
        self.assertFalse(result["records"], "outside the mode the cache is trusted")
        self.config.sr_mode = True
        result = Template._read_pos_data_from_metadata(dict(server_data), local, self.config)
        self.assertEqual([record["id"] for record in result["records"]], [self.dish.id])
