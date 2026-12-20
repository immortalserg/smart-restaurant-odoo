from odoo import api, models


class AutoTranslateMixin(models.AbstractModel):
    """Queue LibreTranslate translations when translatable fields are written.

    Rules:

    * Text written by a person in language L (form view in L, or the Translate dialog)
      is a manual translation for L and is never overwritten automatically.
    * Writing a field in language L through the form makes L the source: every other
      installed language that is not manual is translated again from L.
    * Clearing a language in the Translate dialog removes its manual mark.
    """

    _name = "sr.auto.translate.mixin"
    _description = "Automatic Translation Mixin"

    # Names of ``translate=True`` fields handled by automatic translation.
    _sr_translate_fields = ()

    def _sr_translate_active(self):
        return (
            not self.env.context.get("sr_translate_auto")
            and self.env["sr.translate.job"]._is_enabled()
        )

    def _sr_installed_langs(self):
        return {code for code, _name in self.env["res.lang"].get_installed()} | {"en_US"}

    def _sr_queue_from(self, field_names, source_lang):
        Manual = self.env["sr.translate.manual"]
        Job = self.env["sr.translate.job"]
        langs = self._sr_installed_langs()
        for record in self:
            for field_name in field_names:
                Manual._mark(record, field_name, [source_lang])
                targets = langs - Manual._manual_langs(record, field_name) - {source_lang}
                Job._enqueue(record, field_name, source_lang, targets)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if records._sr_translate_active():
            source_lang = self.env.lang or "en_US"
            for record, vals in zip(records, vals_list, strict=True):
                names = [f for f in self._sr_translate_fields if isinstance(vals.get(f), str)]
                if names:
                    record._sr_queue_from(names, source_lang)
        return records

    def write(self, vals):
        result = super().write(vals)
        names = [f for f in self._sr_translate_fields if isinstance(vals.get(f), str)]
        if names and self._sr_translate_active():
            self._sr_queue_from(names, self.env.lang or "en_US")
        return result

    def _update_field_translations(self, field_name, translations, digest=None, source_lang=""):
        records = self
        if field_name in self._sr_translate_fields and self._sr_translate_active():
            Manual = self.env["sr.translate.manual"]
            written = [lang for lang, value in translations.items() if value]
            cleared = [lang for lang, value in translations.items() if not value]
            for record in self:
                if written:
                    Manual._mark(record, field_name, written)
                if cleared:
                    Manual._unmark(record, field_name, cleared)
            records = self.with_context(sr_translate_auto=True)
        return super(AutoTranslateMixin, records)._update_field_translations(
            field_name, translations, digest=digest, source_lang=source_lang
        )

    def web_override_translations(self, values):
        """The form's "apply to all languages" action: the new text replaces every
        translation, so it behaves like a fresh source text in the user's language."""
        if not self._sr_translate_active():
            return super().web_override_translations(values)
        names = [f for f in self._sr_translate_fields if f in values]
        result = super(
            AutoTranslateMixin, self.with_context(sr_translate_auto=True)
        ).web_override_translations(values)
        if names:
            Manual = self.env["sr.translate.manual"]
            for field_name in names:
                Manual._unmark(self, field_name, self._sr_installed_langs())
            self._sr_queue_from(names, self.env.lang or "en_US")
        return result

    @api.model
    def _sr_translate_existing(self, source_lang):
        """Queue translations for existing records whose other languages are untranslated.

        A language counts as untranslated when its value equals the source text, which is
        what Odoo stores when a record is created in a non-English language. Manual and
        already different translations are left alone.
        """
        langs = self._sr_installed_langs() - {source_lang}
        count = 0
        Model = self.with_context(active_test=False)
        last_id = 0
        while batch := Model.search([("id", ">", last_id)], order="id", limit=500):
            last_id = batch[-1].id
            count += self._sr_translate_existing_batch(batch, source_lang, langs)
        return count

    def _sr_translate_existing_batch(self, records, source_lang, langs):
        Manual = self.env["sr.translate.manual"]
        Job = self.env["sr.translate.job"]
        count = 0
        for record in records:
            for field_name in self._sr_translate_fields:
                source_text = record.with_context(lang=source_lang)[field_name]
                if not source_text:
                    continue
                manual = Manual._manual_langs(record, field_name)
                targets = {
                    lang
                    for lang in langs - manual
                    if record.with_context(lang=lang)[field_name] == source_text
                }
                if targets:
                    Manual._mark(record, field_name, [source_lang])
                    count += len(Job._enqueue(record, field_name, source_lang, targets))
        return count
