import json
from datetime import timedelta
from pathlib import Path

from odoo import fields, http
from odoo.addons.bus.websocket import WebsocketConnectionHandler
from odoo.http import request

from ..models.kds_ticket import KITCHEN_GROUPS

PAGE = Path(__file__).resolve().parent.parent / "static" / "src" / "kds" / "kds.html"
RECENT_DONE = timedelta(minutes=2)


def _allowed():
    user = request.env.user
    return any(user.has_group(group) for group in KITCHEN_GROUPS)


class KitchenDisplay(http.Controller):
    def _labels(self):
        env = request.env
        return {
            "title": env._("Kitchen"),
            "all": env._("All stations"),
            "new": env._("New"),
            "preparing": env._("Preparing"),
            "ready": env._("Ready"),
            "start": env._("Start"),
            "done": env._("Ready"),
            "handed": env._("Handed over"),
            "table": env._("Table"),
            "cancelled": env._("cancelled"),
            "empty": env._("No orders"),
            "offline": env._("No connection to Odoo"),
            "back": env._("Back"),
        }

    @http.route("/smartrestaurant/kds", type="http", auth="user", methods=["GET"])
    def page(self, **_kw):
        if not _allowed():
            return request.not_found()
        stations = request.env["sr.kds.station"].search([])
        boot = {
            "labels": self._labels(),
            "bus": {
                "channel": request.env["sr.kds.ticket"]._sr_bus_token(),
                "version": WebsocketConnectionHandler._VERSION,
                "last": request.env["bus.bus"].sudo()._bus_last_id(),
            },
            "stations": [{"id": st.id, "name": st.name} for st in stations],
            "lang": (request.env.user.lang or "en_US").replace("_", "-"),
        }
        boot_js = json.dumps(boot).replace("<", "\\u003c")
        html = PAGE.read_text(encoding="utf-8").replace("/*BOOT*/", f"window.SR_KDS = {boot_js};")
        return request.make_response(
            html,
            headers=[
                ("Content-Type", "text/html; charset=utf-8"),
                ("Cache-Control", "no-store"),
            ],
        )

    @http.route("/smartrestaurant/kds/data", type="jsonrpc", auth="user")
    def data(self, station_id=None):
        if not _allowed():
            return {"error": "forbidden"}
        Ticket = request.env["sr.kds.ticket"]
        domain = [
            "|",
            ("state", "!=", "done"),
            ("done_date", ">=", fields.Datetime.now() - RECENT_DONE),
        ]
        if station_id:
            domain.append(("station_id", "=", int(station_id)))
        tickets = Ticket.search(domain, order="create_date, id", limit=200)
        return {
            "now": fields.Datetime.to_string(fields.Datetime.now()),
            "tickets": tickets._sr_kds_data(),
        }

    @http.route("/smartrestaurant/kds/state", type="jsonrpc", auth="user")
    def set_state(self, ticket_id, state=None):
        ticket = request.env["sr.kds.ticket"].browse(int(ticket_id)).exists()
        if not ticket:
            return {"error": "not_found"}
        if state:
            ticket.action_set_state(state)
        else:
            ticket.action_next()
        return {"ok": True, "state": ticket.state}
