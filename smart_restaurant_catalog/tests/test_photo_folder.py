import io
import os
import shutil
import tempfile

from PIL import Image

from odoo.tests import TransactionCase, tagged

from ..models.photo_folder import FOLDER_PARAM, scan_folder


def png(color="red"):
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), color).save(buffer, "PNG")
    return buffer.getvalue()


@tagged("post_install", "-at_install")
class TestPhotoFolder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Template = cls.env["product.template"]
        cls.burger = Template.create({"name": "Burger", "available_in_pos": True})
        cls.cola = Template.create({"name": "Cola Zero", "available_in_pos": True})
        cls.beef = Template.create(
            {"name": "Beef", "sr_is_ingredient": True, "default_code": "ING-1", "type": "consu"}
        )
        cls.parent = cls.env["pos.category"].create({"name": "Food"})
        cls.rolls = cls.env["pos.category"].create(
            {"name": "Rolls To Go", "parent_id": cls.parent.id}
        )
        cls.Files = cls.env["sr.photo.file"]

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        self.env["ir.config_parameter"].sudo().set_str(FOLDER_PARAM, self.folder)

    def put(self, relative, content=None, mtime=None):
        path = os.path.join(self.folder, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(png() if content is None else content)
        if mtime:
            os.utime(path, (mtime, mtime))
        return path

    def files(self):
        return {record.path: record for record in self.Files.search([])}

    def test_scan_targets(self):
        self.put("dishes/burger.jpg")
        self.put("Ингредиенты/beef.png")
        self.put("categories/rolls-to-go.png")
        self.put("loose.jpg")
        self.put("dishes/.hidden.jpg")
        self.put("dishes/readme.txt", b"x")
        found = {relative: target for relative, target, _path in scan_folder(self.folder)}
        self.assertEqual(
            found,
            {
                "dishes/burger.jpg": "dish",
                "Ингредиенты/beef.png": "ingredient",
                "categories/rolls-to-go.png": "category",
                "loose.jpg": "all",
            },
        )

    def test_sync_saves_and_reports(self):
        self.put("dishes/Burger.jpg")
        self.put("dishes/cola_zero (1).png")
        self.put("ingredients/ING-1.png")
        self.put("categories/Food - Rolls To Go.png")
        self.put("dishes/burger.png", png("blue"))
        self.put("dishes/unknown.jpg")
        self.put("dishes/beef.jpg")  # an ingredient, not a dish
        fries = self.env["product.template"].create({"name": "Fries", "available_in_pos": True})
        self.put("dishes/fries.jpg", b"not an image")
        counts = self.Files._sync()
        files = self.files()
        self.assertEqual(counts["saved"], 4)
        self.assertTrue(self.burger.image_1920)
        self.assertTrue(self.cola.image_1920)
        self.assertTrue(self.beef.image_1920)
        self.assertTrue(self.rolls.image_512)
        self.assertEqual(files["dishes/Burger.jpg"].state, "synced")
        self.assertEqual(files["dishes/burger.png"].state, "duplicate")
        self.assertEqual(files["dishes/unknown.jpg"].state, "unmatched")
        self.assertEqual(files["dishes/beef.jpg"].state, "unmatched")
        self.assertEqual(files["dishes/fries.jpg"].state, "invalid")
        self.assertFalse(fries.image_1920)
        self.assertEqual(files["categories/Food - Rolls To Go.png"].pos_category_id, self.rolls)

    def test_suggestion_confirm(self):
        self.put("dishes/Burgr.jpg")
        self.Files._sync()
        record = self.files()["dishes/Burgr.jpg"]
        self.assertEqual(record.state, "suggested")
        self.assertEqual(record.product_tmpl_id, self.burger)
        self.assertFalse(self.burger.image_1920)
        record.action_confirm()
        self.assertEqual(record.state, "synced")
        self.assertTrue(record.manual)
        self.assertTrue(self.burger.image_1920)

    def test_manual_choice_survives_sync(self):
        self.put("dishes/house special.jpg")
        self.Files._sync()
        record = self.files()["dishes/house special.jpg"]
        record.product_tmpl_id = self.cola
        self.assertTrue(record.manual)
        record.action_confirm()
        self.assertTrue(self.cola.image_1920)
        self.Files._sync(force=True)
        self.assertEqual(record.state, "synced")
        self.assertEqual(record.product_tmpl_id, self.cola)

    def test_changed_file_is_saved_again_and_removed_file_dropped(self):
        path = self.put("dishes/burger.jpg", png("red"), mtime=1_000_000)
        self.Files._sync()
        first = self.burger.image_1920.content
        counts = self.Files._sync()
        self.assertEqual(counts["unchanged"], 1)
        self.put("dishes/burger.jpg", png("green"), mtime=2_000_000)
        counts = self.Files._sync()
        self.assertEqual(counts["saved"], 1)
        self.assertNotEqual(self.burger.image_1920.content, first)
        os.remove(path)
        counts = self.Files._sync()
        self.assertEqual(counts["removed"], 1)
        self.assertFalse(self.Files.search([]))
        self.assertTrue(self.burger.image_1920, "Odoo keeps its own copy")

    def test_unmatched_file_matches_after_rename(self):
        self.put("dishes/Chicken Roll.jpg")
        self.Files._sync()
        self.assertEqual(self.files()["dishes/Chicken Roll.jpg"].state, "unmatched")
        self.cola.name = "Chicken Roll"
        self.Files._sync()
        self.assertEqual(self.files()["dishes/Chicken Roll.jpg"].state, "synced")
        self.assertTrue(self.cola.image_1920)

    def test_cron_without_folder_does_nothing(self):
        self.env["ir.config_parameter"].sudo().set_str(FOLDER_PARAM, "/nonexistent/sr/photos")
        self.Files._cron_sync()
        self.assertFalse(self.Files.search([]))

    def test_wizard_from_folder(self):
        self.put("dishes/burger.jpg")
        self.put("categories/rolls to go.png")
        wizard = self.env["sr.catalog.photo.upload"].create({"source": "folder"})
        wizard.action_preview()
        lines = {line.filename: line for line in wizard.line_ids}
        self.assertEqual(lines["dishes/burger.jpg"].product_tmpl_id, self.burger)
        self.assertEqual(lines["categories/rolls to go.png"].pos_category_id, self.rolls)
        wizard.action_apply()
        self.assertTrue(self.rolls.image_512)
        files = self.files()
        self.assertEqual(files["dishes/burger.jpg"].state, "synced")
        counts = self.Files._sync()
        self.assertEqual(counts["unchanged"], 2)

    def test_settings_control_cron(self):
        settings = self.env["res.config.settings"].create(
            {"sr_photo_auto_sync": True, "sr_photo_sync_interval": 5}
        )
        settings.execute()
        cron = self.env.ref("smart_restaurant_catalog.ir_cron_sr_photo_sync")
        self.assertTrue(cron.active)
        self.assertEqual(cron.interval_number, 5)
        values = self.env["res.config.settings"].create({})
        self.assertTrue(values.sr_photo_auto_sync)
        self.assertEqual(values.sr_photo_sync_interval, 5)
