from datetime import timedelta

from odoo import api, fields, models

from .settings import kds_enabled


class SrDashboard(models.AbstractModel):
    _inherit = "sr.dashboard"

    def _sr_kds_allowed(self):
        if not kds_enabled(self.env):
            return False
        return self._sr_has_any_group(
            "smart_restaurant_base.group_cook", "point_of_sale.group_pos_user"
        )

    @api.model
    def _sr_dashboard_sections(self):
        sections = super()._sr_dashboard_sections()
        if not self._sr_kds_allowed():
            return sections
        kitchen = sections.setdefault("kitchen", [])
        stations = (
            self.env["sr.kds.station"]
            .sudo()
            .search([("company_id", "in", [False, *self.env.companies.ids])])
        )
        if len(stations) > 1:
            kitchen.append(
                self._sr_url_item(
                    "/smartrestaurant/kds?station=all",
                    self.env._("Kitchen screen: all stations"),
                    "grid_view",
                    self.env._("Every ticket on one screen"),
                    sequence=5,
                )
            )
        for station in stations:
            kitchen.append(
                self._sr_url_item(
                    f"/smartrestaurant/kds?station={station.id}",
                    self.env._("Kitchen screen: %s", station.name),
                    "desktop_windows",
                    self.env._("Opens in a new window, for a kitchen tablet"),
                    sequence=10,
                )
            )
        kitchen.append(
            self._sr_action_item(
                "smart_restaurant_kds.action_sr_kds_ticket",
                self.env._("Kitchen tickets"),
                "confirmation_number",
                self.env._("History and states of the tickets"),
                sequence=40,
            )
        )
        if self.env.user.has_group("point_of_sale.group_pos_manager"):
            kitchen.append(
                self._sr_action_item(
                    "smart_restaurant_kds.action_sr_kds_station",
                    self.env._("Kitchen stations"),
                    "account_tree",
                    self.env._("Which categories go to which screen"),
                    sequence=50,
                )
            )
        return sections

    @api.model
    def _sr_dashboard_kpis(self):
        kpis = super()._sr_dashboard_kpis()
        if not self._sr_kds_allowed():
            return kpis
        Ticket = self.env["sr.kds.ticket"].sudo()
        since = fields.Datetime.now() - timedelta(hours=12)
        domain = [("create_date", ">=", since), ("company_id", "in", self.env.companies.ids)]
        counts = dict.fromkeys(("new", "preparing", "ready"), 0)
        for state, count in Ticket._read_group(
            [*domain, ("state", "in", list(counts))], ["state"], ["__count"]
        ):
            counts[state] = count
        late = Ticket.search_count(
            [
                *domain,
                ("state", "in", ["new", "preparing"]),
                ("create_date", "<", fields.Datetime.now() - timedelta(minutes=15)),
            ]
        )
        kpis += [
            {"label": self.env._("New in the kitchen"), "value": counts["new"], "state": "new"},
            {"label": self.env._("Preparing"), "value": counts["preparing"], "state": "preparing"},
            {"label": self.env._("Ready to hand over"), "value": counts["ready"], "state": "ready"},
            {
                "label": self.env._("Waiting over 15 min"),
                "value": late,
                "state": "late" if late else "",
            },
        ]
        return kpis
