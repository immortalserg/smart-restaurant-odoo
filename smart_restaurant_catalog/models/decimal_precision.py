from odoo import api, models

# Recipes count small amounts (5 g of spice, 10 ml of sauce) of ingredients kept in
# kg or L. Odoo rounds quantities with the "Product Unit" precision (2 digits by
# default), so 0.004 kg becomes 0 and the POS order cannot be saved ("Conversion
# Error ... result in a zero quantity"). Three digits keep grams and millilitres.
MIN_UNIT_DIGITS = 3


class DecimalPrecision(models.Model):
    _inherit = "decimal.precision"

    @api.model
    def _sr_ensure_unit_precision(self):
        precision = self.env.ref("uom.decimal_product_uom", raise_if_not_found=False)
        if not precision:
            precision = self.search([("name", "=", "Product Unit")], limit=1)
        if precision and precision.digits < MIN_UNIT_DIGITS:
            precision.digits = MIN_UNIT_DIGITS
        return True
