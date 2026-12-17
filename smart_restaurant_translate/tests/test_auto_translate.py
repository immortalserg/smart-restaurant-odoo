from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..models.translate_job import libretranslate_code

SUPPORTED = {"en", "ru", "fr", "de", "pt-BR", "zh-Hans"}
DICTIONARY = {
    ("ru", "en"): {"Кухня": "Kitchen", "Еда": "Food", "Бар": "Bar"},
    ("ru", "fr"): {"Кухня": "Cuisine", "Еда": "Nourriture", "Бар": "Bar"},
    ("fr", "en"): {"Grill": "Grill"},
    ("fr", "ru"): {"Grill": "Гриль"},
    ("en", "ru"): {"Food": "Еда"},
    ("en", "fr"): {"Food": "Nourriture"},
    ("en", "de"): {"Food": "Lebensmittel"},
}
LANGUAGE_OF = {"Food": "en", "Grill": "fr", "Кухня": "ru", "Еда": "ru", "Бар": "ru"}


def fake_translate(self, text, source, target):
    return DICTIONARY[(source, target)][text]


def fake_detect(self, text):
    return [(LANGUAGE_OF.get(text, "ru"), 90.0)]


@tagged("post_install", "-at_install")
class TestAutoTranslate(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for code in ("ru_RU", "fr_FR"):
            cls.env["res.lang"]._activate_lang(code)
        params = cls.env["ir.config_parameter"].sudo()
        params.set_bool("smart_restaurant_translate.enabled", True)
        params.set_str("smart_restaurant_translate.url", "http://libretranslate.test")
        cls.Job = cls.env["sr.translate.job"]
        cls.Station = cls.env["sr.kds.station"]

    def _jobs(self, record):
        return self.Job.search(
            [("res_model", "=", record._name), ("res_id", "=", record.id)], order="id"
        )

    def _run_queue(self, translate=fake_translate, detect=fake_detect):
        """Process the queue until empty (re-sourced jobs queue new ones)."""
        processed = self.Job
        Job = type(self.Job)
        with (
            patch.object(Job, "_lt_translate", translate),
            patch.object(Job, "_lt_detect", detect),
        ):
            for _round in range(3):
                jobs = self.Job.search([("state", "=", "queued")], order="id") - processed
                if not jobs:
                    break
                cache = {}
                for job in jobs:
                    job._process(SUPPORTED, cache)
                processed |= jobs
        return processed

    def _run_queue_once(self, translate):
        jobs = self.Job.search([("state", "=", "queued")], order="id")
        Job = type(self.Job)
        with (
            patch.object(Job, "_lt_translate", translate),
            patch.object(Job, "_lt_detect", fake_detect),
        ):
            for job in jobs:
                job._process(SUPPORTED, {})

    def _names(self, record):
        return {lang: record.with_context(lang=lang).name for lang in ("en_US", "ru_RU", "fr_FR")}

    def test_create_in_russian_translates_other_languages(self):
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        queued = self._jobs(station).filtered(lambda j: j.state == "queued")
        self.assertEqual(set(queued.mapped("target_lang")), {"en_US", "fr_FR"})
        self._run_queue()
        self.assertEqual(
            self._names(station), {"en_US": "Kitchen", "ru_RU": "Кухня", "fr_FR": "Cuisine"}
        )

    def test_pos_category_and_product_are_translated(self):
        category = self.env["pos.category"].with_context(lang="ru_RU").create({"name": "Еда"})
        product = self.env["product.template"].with_context(lang="ru_RU").create({"name": "Бар"})
        self._run_queue()
        self.assertEqual(category.with_context(lang="fr_FR").name, "Nourriture")
        self.assertEqual(product.with_context(lang="en_US").name, "Bar")

    def test_manual_translation_is_never_overwritten(self):
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        # The user fixes French in the Translate dialog before the queue runs.
        station.update_field_translations("name", {"fr_FR": "Cuisine chaude"})
        jobs = self._run_queue()
        self.assertEqual(station.with_context(lang="fr_FR").name, "Cuisine chaude")
        self.assertEqual(jobs.filtered(lambda j: j.target_lang == "fr_FR").state, "skipped")
        # A later change of the Russian source retranslates English only.
        station.with_context(lang="ru_RU").write({"name": "Бар"})
        targets = self._jobs(station).filtered(lambda j: j.state == "queued").mapped("target_lang")
        self.assertEqual(targets, ["en_US"])

    def test_editing_in_another_language_makes_it_the_source(self):
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        self._run_queue()
        station.with_context(lang="fr_FR").write({"name": "Grill"})
        targets = self._jobs(station).filtered(lambda j: j.state == "queued").mapped("target_lang")
        # Russian was written by a person, so only English follows the French text.
        self.assertEqual(targets, ["en_US"])
        self._run_queue()
        self.assertEqual(
            self._names(station), {"en_US": "Grill", "ru_RU": "Кухня", "fr_FR": "Grill"}
        )

    def test_clearing_manual_translation_allows_auto_again(self):
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        station.update_field_translations("name", {"fr_FR": "Cuisine chaude"})
        station.update_field_translations("name", {"fr_FR": False})
        station.with_context(lang="ru_RU").write({"name": "Кухня"})
        self._run_queue()
        self.assertEqual(station.with_context(lang="fr_FR").name, "Cuisine")

    def test_stale_job_is_cancelled(self):
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        first = self._jobs(station)
        station.with_context(lang="ru_RU").write({"name": "Бар"})
        self.assertEqual(set(first.mapped("state")), {"cancelled"})
        self._run_queue()
        self.assertEqual(station.with_context(lang="en_US").name, "Bar")

    def test_service_error_retries_then_fails(self):
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})

        def broken(self, text, source, target):
            raise ConnectionError("LibreTranslate down")

        for _attempt in range(4):
            self._run_queue_once(broken)
        jobs = self._jobs(station)
        self.assertEqual(set(jobs.mapped("state")), {"queued"})
        self.assertEqual(set(jobs.mapped("attempts")), {4})
        self._run_queue_once(broken)
        self.assertEqual(set(jobs.mapped("state")), {"failed"})
        jobs.action_retry()
        self._run_queue()
        self.assertEqual(station.with_context(lang="fr_FR").name, "Cuisine")

    def test_disabled_does_not_queue(self):
        self.env["ir.config_parameter"].sudo().set_bool("smart_restaurant_translate.enabled", False)
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        self.assertFalse(self._jobs(station))

    def test_translate_existing_records(self):
        self.env["ir.config_parameter"].sudo().set_bool("smart_restaurant_translate.enabled", False)
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        other = self.Station.with_context(lang="ru_RU").create({"name": "Бар"})
        other.update_field_translations("name", {"fr_FR": "Comptoir"})
        self.env["ir.config_parameter"].sudo().set_bool("smart_restaurant_translate.enabled", True)
        self.Station._sr_translate_existing("ru_RU")
        self._run_queue()
        self.assertEqual(station.with_context(lang="fr_FR").name, "Cuisine")
        # An existing different translation is kept.
        self.assertEqual(other.with_context(lang="fr_FR").name, "Comptoir")
        self.assertEqual(other.with_context(lang="en_US").name, "Bar")

    def test_unsupported_language_is_skipped(self):
        self.env["res.lang"]._activate_lang("lb_LU")
        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        self._run_queue()
        job = self._jobs(station).filtered(lambda j: j.target_lang == "lb_LU")
        self.assertEqual(job.state, "skipped")
        self.assertIn("lb_LU", job.error)

    def test_language_code_mapping(self):
        self.assertEqual(libretranslate_code("fr_FR", SUPPORTED), "fr")
        self.assertEqual(libretranslate_code("fr_BE", SUPPORTED), "fr")
        self.assertEqual(libretranslate_code("pt_BR", SUPPORTED), "pt-BR")
        self.assertEqual(libretranslate_code("zh_CN", SUPPORTED), "zh-Hans")
        self.assertIsNone(libretranslate_code("lb_LU", SUPPORTED))

    def test_english_name_typed_in_russian_interface(self):
        self.env["res.lang"]._activate_lang("de_DE")
        category = self.env["pos.category"].with_context(lang="ru_RU").create({"name": "Food"})
        self._run_queue()
        self.assertEqual(
            {
                lang: category.with_context(lang=lang).name
                for lang in ("en_US", "ru_RU", "fr_FR", "de_DE")
            },
            {"en_US": "Food", "ru_RU": "Еда", "fr_FR": "Nourriture", "de_DE": "Lebensmittel"},
        )
        Manual = self.env["sr.translate.manual"]
        self.assertEqual(Manual._manual_langs(category, "name"), {"en_US"})

    def test_existing_english_name_with_russian_user(self):
        """The reported case: "Food" created before the module, then translated with a
        Russian interface."""
        self.env["ir.config_parameter"].sudo().set_bool("smart_restaurant_translate.enabled", False)
        category = self.env["pos.category"].with_context(lang="ru_RU").create({"name": "Food"})
        self.env["ir.config_parameter"].sudo().set_bool("smart_restaurant_translate.enabled", True)
        self.env["pos.category"]._sr_translate_existing("ru_RU")
        self._run_queue()
        self.assertEqual(category.with_context(lang="ru_RU").name, "Еда")
        self.assertEqual(category.with_context(lang="fr_FR").name, "Nourriture")

    def test_low_confidence_detection_keeps_user_language(self):
        def unsure(self, text):
            return [("en", 20.0)]

        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        self._run_queue(detect=unsure)
        self.assertEqual(station.with_context(lang="ru_RU").name, "Кухня")
        self.assertEqual(station.with_context(lang="en_US").name, "Kitchen")

    def test_detection_can_be_disabled(self):
        self.env["ir.config_parameter"].sudo().set_bool(
            "smart_restaurant_translate.no_detect", True
        )
        calls = []

        def spy(self, text):
            calls.append(text)
            return [("en", 99.0)]

        self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        self._run_queue(detect=spy)
        self.assertFalse(calls)

    def test_detection_failure_translates_from_user_language(self):
        def down(self, text):
            raise ConnectionError("detect down")

        station = self.Station.with_context(lang="ru_RU").create({"name": "Кухня"})
        self._run_queue(detect=down)
        self.assertEqual(station.with_context(lang="fr_FR").name, "Cuisine")

    def test_russian_text_saved_from_english_interface(self):
        """The reported queue: names typed in Russian while the interface was English are
        stored only as en_US; translating into en_US must not change the Russian source."""
        self.env["ir.config_parameter"].sudo().set_bool("smart_restaurant_translate.enabled", False)
        station = self.Station.with_context(lang="en_US").create({"name": "Кухня"})
        self.assertNotIn("ru_RU", dict(station._get_stored_translations("name")))
        self.env["ir.config_parameter"].sudo().set_bool("smart_restaurant_translate.enabled", True)
        self.Station._sr_translate_existing("ru_RU")
        jobs = self._run_queue()
        self.assertEqual(
            self._names(station), {"en_US": "Kitchen", "ru_RU": "Кухня", "fr_FR": "Cuisine"}
        )
        self.assertNotIn("cancelled", jobs.mapped("state"))

    def test_settings_block_in_smart_restaurant_section(self):
        arch = self.env["res.config.settings"].get_views([(False, "form")])["views"]["form"]["arch"]
        section = arch[arch.index('name="smart_restaurant_base"') :]
        self.assertIn("sr_translate_url", section)
