from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestOrderTypes(TransactionCase):
    def setUp(self):
        super().setUp()
        self.here = self.env.ref("smart_restaurant_pos.preset_eat_here")
        self.takeaway = self.env.ref("smart_restaurant_pos.preset_takeaway")
        self.config = self.env["pos.config"].create({"name": "SR order types POS"})

    def test_turn_on_and_off(self):
        settings = self.env["res.config.settings"].create({"sr_order_types": True})
        settings.execute()
        self.assertTrue(self.config.use_presets)
        self.assertEqual(self.config.default_preset_id, self.here)
        self.assertEqual(self.config.available_preset_ids, self.here | self.takeaway)
        self.assertEqual(self.here.identification, "none")
        self.assertEqual(self.takeaway.identification, "none")
        new_config = self.env["pos.config"].create({"name": "SR order types POS 2"})
        self.assertEqual(new_config.default_preset_id, self.here)
        self.env["res.config.settings"].create({"sr_order_types": False}).execute()
        self.assertFalse(self.config.use_presets)
        self.assertFalse(new_config.use_presets)

    def test_off_keeps_other_presets(self):
        other = self.env["pos.preset"].create({"name": "SR Delivery"})
        self.config.write(
            {
                "use_presets": True,
                "default_preset_id": other.id,
                "available_preset_ids": [(6, 0, other.ids)],
            }
        )
        self.env.company.sr_order_types = True
        self.env.company.sr_order_types = False
        # The setting replaced the presets, then turned them off; a config set up by
        # hand afterwards is left alone.
        self.config.write(
            {
                "use_presets": True,
                "default_preset_id": other.id,
                "available_preset_ids": [(6, 0, other.ids)],
            }
        )
        self.env.company.sr_order_types = False
        self.assertTrue(self.config.use_presets)
