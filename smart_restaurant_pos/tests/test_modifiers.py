from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestModifiers(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.env["res.lang"]._activate_lang("fr_FR")
        cls.env.ref("smart_restaurant_pos.attribute_without").update_field_translations(
            "name", {"en_US": "Without", "fr_FR": "Sans"}
        )
        Template = cls.env["product.template"]
        unit = cls.env.ref("uom.product_uom_unit")

        def ingredient(name):
            return Template.create({"name": name, "sr_is_ingredient": True, "type": "consu"})

        cls.onion = ingredient("Onion")
        cls.sauce = ingredient("Garlic mayo")
        cls.bread = ingredient("Paratha")
        cls.cheese = ingredient("Mozzarella cheese")
        cls.roll = Template.create({"name": "Chicken Roll", "available_in_pos": True})
        cls.bom = cls.env["mrp.bom"].create(
            {
                "product_tmpl_id": cls.roll.id,
                "type": "phantom",
                "bom_line_ids": [
                    (0, 0, {"product_id": cls.bread.product_variant_id.id, "product_qty": 1}),
                    (
                        0,
                        0,
                        {
                            "product_id": cls.onion.product_variant_id.id,
                            "product_qty": 0.02,
                            "sr_removable": True,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "product_id": cls.sauce.product_variant_id.id,
                            "product_qty": 0.03,
                            "sr_removable": True,
                        },
                    ),
                ],
            }
        )
        cls.extra = cls.env["sr.dish.extra"].create(
            {
                "product_tmpl_id": cls.roll.id,
                "ingredient_id": cls.cheese.product_variant_id.id,
                "uom_id": unit.id,
                "extra_price": 1.0,
            }
        )
        cls.without = cls.env.ref("smart_restaurant_pos.attribute_without")
        cls.extras = cls.env.ref("smart_restaurant_pos.attribute_extras")

    def line(self, attribute, dish=None):
        dish = dish or self.roll
        return dish.attribute_line_ids.filtered(lambda rec: rec.attribute_id == attribute)

    def names(self, attribute, dish=None):
        return set(self.line(attribute, dish).value_ids.mapped("name"))

    def prices(self, attribute):
        return {
            ptav.name: ptav.price_extra for ptav in self.line(attribute).product_template_value_ids
        }

    def test_built_from_recipe_and_extras(self):
        self.assertEqual(self.without.display_type, "multi")
        self.assertEqual(self.without.create_variant, "no_variant")
        self.assertEqual(self.names(self.without), {"Without Onion", "Without Garlic mayo"})
        self.assertEqual(self.prices(self.extras), {"+ Mozzarella cheese": 1.0})
        self.assertEqual(
            self.prices(self.without), {"Without Onion": 0.0, "Without Garlic mayo": 0.0}
        )
        self.assertEqual(len(self.roll.product_variant_ids), 1, "no variants are created")

    def test_recipe_changes_follow(self):
        onion_line = self.bom.bom_line_ids.filtered(
            lambda rec: rec.product_id.product_tmpl_id == self.onion
        )
        onion_line.sr_removable = False
        self.assertEqual(self.names(self.without), {"Without Garlic mayo"})
        bread_line = self.bom.bom_line_ids.filtered(
            lambda rec: rec.product_id.product_tmpl_id == self.bread
        )
        bread_line.sr_removable = True
        self.assertEqual(self.names(self.without), {"Without Garlic mayo", "Without Paratha"})
        (self.bom.bom_line_ids - onion_line).unlink()
        self.assertFalse(self.line(self.without))
        self.extra.extra_price = 1.5
        self.assertEqual(self.prices(self.extras), {"+ Mozzarella cheese": 1.5})
        self.extra.unlink()
        self.assertFalse(self.line(self.extras))

    def test_values_shared_and_renamed_in_all_languages(self):
        burger = self.env["product.template"].create({"name": "Burger"})
        self.env["mrp.bom"].create(
            {
                "product_tmpl_id": burger.id,
                "type": "phantom",
                "bom_line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.onion.product_variant_id.id,
                            "sr_removable": True,
                        },
                    )
                ],
            }
        )
        onion_value = self.line(self.without, burger).value_ids
        self.assertEqual(
            onion_value,
            self.line(self.without).value_ids.filtered(
                lambda rec: rec.sr_ingredient_id == self.onion
            ),
        )
        self.onion.update_field_translations("name", {"en_US": "Onion", "fr_FR": "Oignon"})
        self.assertEqual(onion_value.with_context(lang="fr_FR").name, "Sans Oignon")
        self.assertEqual(onion_value.with_context(lang="en_US").name, "Without Onion")
        self.onion.name = "Red onion"
        self.assertEqual(onion_value.with_context(lang="en_US").name, "Without Red onion")
        self.assertEqual(onion_value.with_context(lang="fr_FR").name, "Sans Oignon")

    def test_other_attributes_untouched_and_rebuild_idempotent(self):
        size = self.env["product.attribute"].create(
            {
                "name": "Size",
                "create_variant": "no_variant",
                "value_ids": [(0, 0, {"name": "Small"}), (0, 0, {"name": "Large"})],
            }
        )
        self.roll.write(
            {
                "attribute_line_ids": [
                    (0, 0, {"attribute_id": size.id, "value_ids": [(6, 0, size.value_ids.ids)]})
                ]
            }
        )
        before = self.roll.attribute_line_ids.product_template_value_ids
        count = self.env["product.template"]._sr_sync_all_modifiers()
        self.assertGreaterEqual(count, 1)
        self.assertEqual(self.roll.attribute_line_ids.product_template_value_ids, before)
        self.assertTrue(self.line(size))

    def test_attribute_rename_updates_values(self):
        self.without.name = "No"
        self.assertEqual(self.names(self.without), {"No Onion", "No Garlic mayo"})

    def test_kit_bom_removed(self):
        self.bom.type = "normal"
        self.assertFalse(self.line(self.without))
        self.assertTrue(self.line(self.extras), "extras do not depend on the recipe")

    def test_settings_button(self):
        action = self.env["res.config.settings"].create({}).action_sr_sync_modifiers()
        self.assertEqual(action["tag"], "display_notification")
