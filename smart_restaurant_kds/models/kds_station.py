from odoo import fields, models


class KdsStation(models.Model):
    """A preparation station (kitchen, bar, grill) that receives order lines."""

    _name = "sr.kds.station"
    _description = "Kitchen Display Station"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    color = fields.Integer()
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    pos_config_ids = fields.Many2many(
        "pos.config",
        string="Points of Sale",
        help="Points of sale whose orders are shown on this station. "
        "Empty means all points of sale of the company.",
    )
    pos_category_ids = fields.Many2many(
        "pos.category",
        string="POS Categories",
        help="Products in these categories (or their subcategories) are prepared here. "
        "Empty means every product.",
    )

    _name_company_unique = models.Constraint(
        "unique (name, company_id)",
        "A station with this name already exists in this company.",
    )

    def _accepts(self, product, pos_config):
        """Return True if this station prepares ``product`` ordered at ``pos_config``."""
        self.ensure_one()
        if self.pos_config_ids and pos_config not in self.pos_config_ids:
            return False
        if not self.pos_category_ids:
            return True
        categories = product.pos_categ_ids
        while categories:
            if categories & self.pos_category_ids:
                return True
            categories = categories.parent_id
        return False
