from odoo import models

# Models whose names are translated automatically. Add new ones here and in
# TRANSLATED_MODELS (translate_job.py).


class PosCategory(models.Model):
    _name = "pos.category"
    _inherit = ["pos.category", "sr.auto.translate.mixin"]
    _sr_translate_fields = ("name",)


class ProductTemplate(models.Model):
    _name = "product.template"
    _inherit = ["product.template", "sr.auto.translate.mixin"]
    _sr_translate_fields = ("name",)


class KdsStation(models.Model):
    _name = "sr.kds.station"
    _inherit = ["sr.kds.station", "sr.auto.translate.mixin"]
    _sr_translate_fields = ("name",)
