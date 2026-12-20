import json

from odoo import api, fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    sr_kds_category_ids_json = fields.Text(
        compute="_compute_sr_kds_category_ids_json",
        help="POS categories sent to the kitchen (JSON list of ids), from the Kitchen "
        "Stations. The POS treats them like categories of a kitchen printer: the Send "
        "button appears and orders create preparation orders.",
    )

    def _sr_kds_stations(self):
        self.ensure_one()
        if not self.company_id.sr_kds_enabled:
            return self.env["sr.kds.station"]
        return (
            self.env["sr.kds.station"]
            .sudo()
            .search(
                [
                    ("company_id", "=", self.company_id.id),
                    "|",
                    ("pos_config_ids", "=", False),
                    ("pos_config_ids", "in", self.ids),
                ]
            )
        )

    @api.depends("company_id.sr_kds_enabled")
    @api.depends_context("company")
    def _compute_sr_kds_category_ids_json(self):
        all_categories = None
        for config in self:
            stations = config._sr_kds_stations()
            if not stations:
                ids = []
            elif any(not station.pos_category_ids for station in stations):
                if all_categories is None:
                    all_categories = (
                        self.env["pos.category"].sudo().search([("id", "!=", False)]).ids
                    )
                ids = all_categories
            else:
                ids = stations.pos_category_ids.ids
            config.sr_kds_category_ids_json = json.dumps(sorted(ids))
