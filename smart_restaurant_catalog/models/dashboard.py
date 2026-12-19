from odoo import api, models


class SrDashboard(models.AbstractModel):
    _inherit = "sr.dashboard"

    @api.model
    def _sr_dashboard_sections(self):
        sections = super()._sr_dashboard_sections()
        if not self.env.user.has_group("point_of_sale.group_pos_manager"):
            return sections
        sections.setdefault("catalog", []).extend(
            [
                self._sr_action_item(
                    "smart_restaurant_catalog.action_sr_ingredients",
                    self.env._("Ingredients"),
                    "inventory_2",
                    sequence=30,
                ),
                self._sr_action_item(
                    "smart_restaurant_catalog.action_sr_recipes",
                    self.env._("Recipes"),
                    "description",
                    self.env._("Ingredients of each dish, removable ones"),
                    sequence=40,
                ),
                self._sr_action_item(
                    "smart_restaurant_catalog.action_sr_catalog_import",
                    self.env._("Import catalog"),
                    "upload",
                    self.env._("XLSX or JSON: ingredients, dishes, recipes"),
                    sequence=50,
                ),
                self._sr_action_item(
                    "smart_restaurant_catalog.action_sr_catalog_export",
                    self.env._("Export catalog"),
                    "download",
                    sequence=60,
                ),
                self._sr_action_item(
                    "smart_restaurant_catalog.action_sr_catalog_photo_upload",
                    self.env._("Upload photos"),
                    "photo_camera",
                    self.env._("Files or ZIP, matched by name"),
                    sequence=70,
                ),
                self._sr_action_item(
                    "smart_restaurant_catalog.action_sr_photo_file",
                    self.env._("Photo folder"),
                    "image",
                    self.env._("Pictures from the shared folder"),
                    sequence=80,
                ),
            ]
        )
        return sections
