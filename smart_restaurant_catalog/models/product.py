from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    sr_is_ingredient = fields.Boolean(
        "Ingredient",
        help="Used in dish recipes. Ingredients are stored products that are not sold "
        "in the Point of Sale.",
    )
    sr_extra_ids = fields.One2many(
        "sr.dish.extra",
        "product_tmpl_id",
        string="Paid extras",
        help="Ingredients a guest can add to this dish for a surcharge.",
    )


class MrpBomLine(models.Model):
    _inherit = "mrp.bom.line"

    sr_removable = fields.Boolean(
        "Removable",
        help="The guest may ask to leave this ingredient out of the dish.",
    )


class DishExtra(models.Model):
    """A paid extra ingredient of a dish (e.g. extra cheese for 1.50)."""

    _name = "sr.dish.extra"
    _description = "Dish Extra Ingredient"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    product_tmpl_id = fields.Many2one(
        "product.template", "Dish", required=True, ondelete="cascade", index=True
    )
    ingredient_id = fields.Many2one("product.product", required=True, ondelete="restrict")
    quantity = fields.Float(default=1.0, digits="Product Unit")
    uom_id = fields.Many2one("uom.uom", "Unit", required=True)
    extra_price = fields.Float(digits="Product Price")
