"""SmartRestaurant dashboard: the home of the app.

Every module adds its buttons by overriding ``_sr_dashboard_sections`` and
``_sr_dashboard_kpis``; buttons are only returned when the user may use them (the
action's groups and read access to its model, or an explicit group check).
"""

from odoo import api, models

SECTIONS = {
    "pos": (10, "shopping_cart"),
    "kitchen": (20, "restaurant"),
    "screens": (30, "tv"),
    "catalog": (40, "book"),
    "config": (90, "settings"),
}


class SrDashboard(models.AbstractModel):
    _name = "sr.dashboard"
    _description = "SmartRestaurant Dashboard"

    # -- helpers for modules ------------------------------------------------------

    @api.model
    def _sr_action_item(self, xmlid, label, icon, description="", sequence=50):
        """A button opening an Odoo action, or None when the user cannot use it."""
        action = self.env.ref(xmlid, raise_if_not_found=False)
        if not action:
            return None
        action = action.sudo()
        if action.group_ids and not (action.group_ids & self.env.user.all_group_ids):
            return None
        model = action.res_model if "res_model" in action._fields else False
        if model and (model not in self.env or not self.env[model].has_access("read")):
            return None
        return {
            "type": "action",
            "action": xmlid,
            "label": label,
            "icon": icon,
            "description": description,
            "sequence": sequence,
        }

    @api.model
    def _sr_url_item(self, url, label, icon, description="", sequence=50, new_window=True):
        return {
            "type": "url",
            "url": url,
            "target": "new" if new_window else "self",
            "label": label,
            "icon": icon,
            "description": description,
            "sequence": sequence,
        }

    @api.model
    def _sr_method_item(self, record, method, label, icon, description="", sequence=50):
        """A button calling a public method of a record that returns an action."""
        return {
            "type": "method",
            "model": record._name,
            "res_id": record.id,
            "method": method,
            "label": label,
            "icon": icon,
            "description": description,
            "sequence": sequence,
        }

    @api.model
    def _sr_has_any_group(self, *xmlids):
        return any(self.env.user.has_group(xmlid) for xmlid in xmlids)

    # -- content ------------------------------------------------------------------

    @api.model
    def _sr_dashboard_sections(self):
        """{section key: [items]}; modules extend it."""
        sections = {key: [] for key in SECTIONS}
        if self._sr_has_any_group("point_of_sale.group_pos_user"):
            configs = self.env["pos.config"].search([("active", "=", True)], limit=20)
            for config in configs:
                session = config.current_session_id
                description = (
                    self.env._("Register open") if session else self.env._("Register closed")
                )
                sections["pos"].append(
                    self._sr_method_item(
                        config,
                        "open_ui",
                        config.name,
                        "payments",
                        description,
                        sequence=10,
                    )
                )
        sections["pos"].append(
            self._sr_action_item(
                "point_of_sale.action_pos_config_kanban",
                self.env._("Point of Sale dashboard"),
                "grid_view",
                self.env._("Open and close registers, sessions"),
                sequence=80,
            )
        )
        sections["pos"].append(
            self._sr_action_item(
                "point_of_sale.action_pos_pos_form",
                self.env._("Orders"),
                "view_list",
                self.env._("Orders of the points of sale"),
                sequence=90,
            )
        )
        if self.env.user.has_group("point_of_sale.group_pos_manager"):
            sections["catalog"] += self._sr_base_catalog_items()
        sections["config"] += [
            self._sr_action_item(
                "smart_restaurant_base.action_sr_settings",
                self.env._("Settings"),
                "tune",
                self.env._("SmartRestaurant settings"),
                sequence=10,
            )
            if self.env.user.has_group("base.group_system")
            else None,
            self._sr_action_item(
                "point_of_sale.action_pos_config_tree",
                self.env._("Points of Sale"),
                "storefront",
                sequence=20,
            )
            if self.env.user.has_group("point_of_sale.group_pos_manager")
            else None,
            self._sr_action_item(
                "base.action_res_users",
                self.env._("Users and roles"),
                "group",
                self.env._("Cooks, cashiers, managers"),
                sequence=30,
            )
            if self.env.user.has_group("base.group_erp_manager")
            else None,
            self._sr_action_item(
                "base.res_lang_act_window", self.env._("Languages"), "public", sequence=40
            )
            if self.env.user.has_group("base.group_system")
            else None,
        ]
        return sections

    @api.model
    def _sr_base_catalog_items(self):
        return [
            self._sr_action_item(
                "point_of_sale.product_template_action_pos_product",
                self.env._("Products"),
                "shopping_bag",
                self.env._("Dishes and drinks sold in the POS"),
                sequence=10,
            ),
            self._sr_action_item(
                "point_of_sale.product_pos_category_action",
                self.env._("POS categories"),
                "folder",
                sequence=20,
            ),
        ]

    @api.model
    def _sr_dashboard_kpis(self):
        """[{label, value, state}]; modules extend it."""
        return []

    @api.model
    def get_dashboard(self):
        titles = {
            "pos": self.env._("Point of Sale"),
            "kitchen": self.env._("Kitchen"),
            "screens": self.env._("Screens"),
            "catalog": self.env._("Catalog"),
            "config": self.env._("Configuration"),
        }
        sections = []
        for key, items in self._sr_dashboard_sections().items():
            items = sorted(
                (item for item in items if item), key=lambda item: item.get("sequence", 50)
            )
            if not items:
                continue
            sequence, icon = SECTIONS.get(key, (50, "circle"))
            sections.append(
                {
                    "key": key,
                    "title": titles.get(key, key),
                    "icon": icon,
                    "sequence": sequence,
                    "items": items,
                }
            )
        sections.sort(key=lambda section: section["sequence"])
        return {
            "user": self.env.user.name,
            "company": self.env.company.name,
            "kpis": self._sr_dashboard_kpis(),
            "sections": sections,
        }
