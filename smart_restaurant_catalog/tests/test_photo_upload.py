import base64
import io
import zipfile

from PIL import Image

from odoo.tests import TransactionCase, tagged

from ..wizard.photo_upload import file_key


def png(color="red"):
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), color).save(buffer, "PNG")
    return buffer.getvalue()


@tagged("post_install", "-at_install")
class TestPhotoUpload(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Template = cls.env["product.template"]
        cls.burger = Template.create({"name": "Burger", "available_in_pos": True})
        cls.cheese_burger = Template.create({"name": "Cheese Burger", "available_in_pos": True})
        cls.cola = Template.create({"name": "Cola Zero", "available_in_pos": True})
        cls.beef = Template.create(
            {"name": "Beef", "sr_is_ingredient": True, "default_code": "ING-1", "type": "consu"}
        )

    def _attachment(self, name, content):
        return self.env["ir.attachment"].create({"name": name, "raw": content})

    def _wizard(self, files, **values):
        attachments = self.env["ir.attachment"]
        for name, content in files:
            attachments |= self._attachment(name, content)
        wizard = self.env["sr.catalog.photo.upload"].create(
            dict(values, attachment_ids=[(6, 0, attachments.ids)])
        )
        wizard.action_preview()
        return wizard

    def _lines(self, wizard):
        return {line.filename: line for line in wizard.line_ids}

    def test_file_key(self):
        self.assertEqual(file_key("photos/Cheese_burger (1).JPG"), "cheese burger")
        self.assertEqual(file_key("cola-zero.png"), "cola zero")

    def test_matching_statuses(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("menu/Cheese_burger (1).jpg", png("blue"))
            zf.writestr("__MACOSX/._x.jpg", b"junk")
        wizard = self._wizard(
            [
                ("BURGER.png", png()),
                ("cola-zero.jpg", png()),
                ("Burgr.jpg", png()),
                ("unknown.jpg", png()),
                ("notes.txt", b"hello"),
                ("photos.zip", archive.getvalue()),
                ("ING-1.png", png()),
            ],
            target="all",
        )
        lines = self._lines(wizard)
        self.assertEqual(lines["BURGER.png"].status, "matched")
        self.assertEqual(lines["BURGER.png"].product_tmpl_id, self.burger)
        self.assertEqual(lines["cola-zero.jpg"].product_tmpl_id, self.cola)
        self.assertEqual(lines["Cheese_burger (1).jpg"].product_tmpl_id, self.cheese_burger)
        self.assertEqual(lines["ING-1.png"].product_tmpl_id, self.beef)
        self.assertEqual(lines["ING-1.png"].status, "matched")
        self.assertEqual(lines["Burgr.jpg"].status, "suggested")
        self.assertFalse(lines["Burgr.jpg"].to_apply)
        self.assertEqual(lines["unknown.jpg"].status, "unmatched")
        self.assertEqual(lines["notes.txt"].status, "invalid")
        self.assertNotIn("._x.jpg", lines)

    def test_target_limits_candidates(self):
        wizard = self._wizard([("ING-1.png", png())], target="dish")
        self.assertEqual(wizard.line_ids.status, "unmatched")

    def test_duplicate_and_apply(self):
        wizard = self._wizard([("burger.png", png("red")), ("Burger.jpg", png("green"))])
        first, second = wizard.line_ids.sorted("sequence")
        self.assertEqual(first.status, "matched")
        self.assertEqual(second.status, "duplicate")
        self.assertFalse(second.to_apply)
        wizard.action_apply()
        self.assertTrue(self.burger.image_1920)
        self.assertEqual(first.result, "done")
        self.assertFalse(wizard.attachment_ids.exists())

    def test_manual_choice(self):
        wizard = self._wizard([("unknown.jpg", png())])
        line = wizard.line_ids
        line.product_tmpl_id = self.cola
        line._onchange_product()
        self.assertEqual(line.status, "manual")
        self.assertTrue(line.to_apply)
        wizard.action_apply()
        self.assertTrue(self.cola.image_1920)

    def test_only_missing_keeps_existing_photo(self):
        self.burger.image_1920 = base64.b64encode(png("yellow")).decode()
        before = self.burger.image_1920.content
        wizard = self._wizard([("burger.png", png("red"))], only_missing=True)
        self.assertFalse(wizard.line_ids.to_apply)
        wizard.action_apply()
        self.assertEqual(self.burger.image_1920.content, before)

    def test_matches_translated_names(self):
        self.env["res.lang"]._activate_lang("ru_RU")
        self.burger.with_context(lang="ru_RU").name = "Бургер"
        wizard = self._wizard([("бургер.jpg", png())])
        self.assertEqual(wizard.line_ids.product_tmpl_id, self.burger)
