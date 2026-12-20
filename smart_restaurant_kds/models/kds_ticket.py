"""Kitchen tickets, created from Odoo's own preparation orders.

Odoo 20 creates a ``pos.prep.order`` with ``pos.prep.line`` records whenever new
items of a kitchen category are sent (Send button, or payment of an order that was
not sent). Every preparation order becomes one ticket per station that prepares at
least one of its products. Quantities taken back later are written to
``pos.prep.line.cancelled`` and show on the existing ticket.
"""

import json
import uuid
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

STATES = [
    ("new", "New"),
    ("preparing", "Preparing"),
    ("ready", "Ready"),
    ("done", "Handed over"),
]
KITCHEN_GROUPS = (
    "smart_restaurant_base.group_cook",
    "point_of_sale.group_pos_user",
)
BUS_TOKEN_PARAM = "smart_restaurant_kds.bus_token"
POS_NOTIFICATION = "SR_KDS"
KITCHEN_NOTIFICATION = "sr_kds_update"
NEXT_STATE = {"new": "preparing", "preparing": "ready", "ready": "done"}


class KdsTicket(models.Model):
    _name = "sr.kds.ticket"
    _description = "Kitchen Ticket"
    _order = "create_date, id"

    station_id = fields.Many2one("sr.kds.station", required=True, index=True, ondelete="cascade")
    prep_order_id = fields.Many2one("pos.prep.order", index=True, ondelete="set null")
    pos_order_id = fields.Many2one("pos.order", index=True, ondelete="cascade")
    company_id = fields.Many2one(related="station_id.company_id", store=True)
    config_id = fields.Many2one(related="pos_order_id.config_id", store=True)
    number = fields.Char(compute="_compute_order_info", store=True)
    table_name = fields.Char(compute="_compute_order_info", store=True)
    preset_name = fields.Char(compute="_compute_order_info", store=True)
    customer_name = fields.Char(compute="_compute_order_info", store=True)
    line_ids = fields.One2many("sr.kds.ticket.line", "ticket_id")
    state = fields.Selection(STATES, default="new", required=True, index=True)
    preparing_date = fields.Datetime(readonly=True)
    preparing_uid = fields.Many2one("res.users", readonly=True)
    ready_date = fields.Datetime(readonly=True)
    ready_uid = fields.Many2one("res.users", readonly=True)
    done_date = fields.Datetime(readonly=True)
    done_uid = fields.Many2one("res.users", readonly=True)

    @api.depends(
        "pos_order_id.tracking_number",
        "pos_order_id.floating_order_name",
        "pos_order_id.partner_id",
        "pos_order_id.preset_id",
    )
    def _compute_order_info(self):
        for ticket in self:
            order = ticket.pos_order_id
            table = order["table_id"] if "table_id" in order._fields else False
            ticket.number = order.tracking_number or order.name or ""
            ticket.table_name = str(table.table_number) if table else ""
            ticket.preset_name = order.preset_id.name or ""
            floating = order.floating_order_name
            if floating and floating == ticket.number:
                floating = False  # a direct sale is named after its number
            ticket.customer_name = floating or order.partner_id.name or ""

    def _sr_check_kitchen_user(self):
        user = self.env.user
        if not any(user.has_group(group) for group in KITCHEN_GROUPS):
            raise AccessError(self.env._("Only kitchen and POS users can change kitchen tickets."))

    def action_set_state(self, state):
        """Move tickets to ``state``, recording who and when."""
        self._sr_check_kitchen_user()
        if state not in dict(STATES):
            raise UserError(self.env._("Unknown state %s", state))
        now = fields.Datetime.now()
        for ticket in self:
            vals = {"state": state}
            if state != "new":
                vals[f"{state}_date"] = now
                vals[f"{state}_uid"] = self.env.uid
            ticket.sudo().write(vals)
        self._sr_notify()
        return True

    def action_next(self):
        for ticket in self:
            if ticket.state in NEXT_STATE:
                ticket.action_set_state(NEXT_STATE[ticket.state])
        return True

    # -- real time ----------------------------------------------------------------

    @api.model
    def _sr_bus_token(self):
        """Secret bus channel of the kitchen screens (like the access token of a POS)."""
        params = self.env["ir.config_parameter"].sudo()
        token = params.get_str(BUS_TOKEN_PARAM)
        if not token:
            token = uuid.uuid4().hex
            params.set_str(BUS_TOKEN_PARAM, token)
        return token

    def _sr_pos_data(self):
        self.ensure_one()
        return {
            "id": self.id,
            "order_id": self.pos_order_id.id,
            "order_uuid": self.pos_order_id.uuid,
            "table_id": self.pos_order_id["table_id"].id
            if "table_id" in self.pos_order_id._fields
            else False,
            "number": self.number,
            "station": self.station_id.name,
            "state": self.state,
            "created": fields.Datetime.to_string(self.create_date),
            "ready": fields.Datetime.to_string(self.ready_date) if self.ready_date else None,
        }

    def _sr_notify(self):
        """Tell the POS of each order and the kitchen screens that tickets changed."""
        if not self:
            return
        self.env["bus.bus"]._sendone(self._sr_bus_token(), KITCHEN_NOTIFICATION, {})
        for config in self.config_id:
            tickets = self.filtered(lambda t, cfg=config: t.config_id == cfg)
            config._notify(POS_NOTIFICATION, [ticket._sr_pos_data() for ticket in tickets])

    @api.model
    def sr_pos_status(self, config_id):
        """Kitchen tickets of the open orders of a POS, for its status badges."""
        config = self.env["pos.config"].browse(int(config_id))
        if not config.company_id.sr_kds_enabled:
            return []
        since = fields.Datetime.now() - timedelta(hours=12)
        tickets = self.search(
            [
                ("config_id", "=", int(config_id)),
                ("create_date", ">=", since),
                "|",
                ("state", "!=", "done"),
                ("done_date", ">=", fields.Datetime.now() - timedelta(minutes=2)),
            ],
            limit=500,
        )
        return [ticket._sr_pos_data() for ticket in tickets]

    def _sr_kds_data(self):
        """Data of these tickets for the kitchen screen."""
        result = []
        for ticket in self:
            result.append(
                {
                    "id": ticket.id,
                    "number": ticket.number,
                    "table": ticket.table_name,
                    "preset": ticket.preset_name,
                    "customer": ticket.customer_name,
                    "state": ticket.state,
                    "created": fields.Datetime.to_string(ticket.create_date),
                    "ready": fields.Datetime.to_string(ticket.ready_date)
                    if ticket.ready_date
                    else None,
                    "lines": [line._sr_kds_data() for line in ticket.line_ids],
                }
            )
        return result

    @api.model
    def _sr_create_from_prep_lines(self, prep_lines):
        """Create tickets for newly created preparation lines."""
        Station = self.env["sr.kds.station"].sudo()
        tickets = self.browse()
        for prep_order in prep_lines.prep_order_id:
            order = prep_order.pos_order_id
            if not order:
                continue
            lines = prep_lines.filtered(
                lambda rec, po=prep_order: rec.prep_order_id == po and rec.quantity > 0
            )
            if not order.company_id.sr_kds_enabled:
                continue
            stations = Station.search([("company_id", "=", order.company_id.id)])
            for station in stations:
                accepted = lines.filtered(
                    lambda rec, st=station, cfg=order.config_id: (
                        rec.product_id and st._accepts(rec.product_id, cfg)
                    )
                )
                if not accepted:
                    continue
                ticket = self.sudo().search(
                    [("prep_order_id", "=", prep_order.id), ("station_id", "=", station.id)],
                    limit=1,
                )
                if not ticket:
                    ticket = self.sudo().create(
                        {
                            "station_id": station.id,
                            "prep_order_id": prep_order.id,
                            "pos_order_id": order.id,
                        }
                    )
                ticket.line_ids = [(0, 0, {"prep_line_id": line.id}) for line in accepted]
                tickets |= ticket
        tickets._sr_notify()
        return tickets


class KdsTicketLine(models.Model):
    _name = "sr.kds.ticket.line"
    _description = "Kitchen Ticket Line"
    _order = "id"

    ticket_id = fields.Many2one("sr.kds.ticket", required=True, index=True, ondelete="cascade")
    prep_line_id = fields.Many2one("pos.prep.line", ondelete="set null")
    product_id = fields.Many2one(related="prep_line_id.product_id", store=True)
    quantity = fields.Float(related="prep_line_id.quantity", store=True)
    cancelled = fields.Float(related="prep_line_id.cancelled", store=True)
    name = fields.Char(compute="_compute_name", store=True)
    note = fields.Char(compute="_compute_name", store=True)

    @api.depends("prep_line_id.pos_order_line_id", "prep_line_id.product_id")
    def _compute_name(self):
        for line in self:
            pos_line = line.prep_line_id.pos_order_line_id
            line.name = (
                pos_line.full_product_name or line.product_id.display_name or line.name or ""
            )
            notes = []
            if pos_line.note:
                try:
                    notes += [
                        item.get("text", "") if isinstance(item, dict) else str(item)
                        for item in json.loads(pos_line.note)
                    ]
                except (ValueError, TypeError):
                    notes.append(pos_line.note)
            if pos_line.customer_note:
                notes.append(pos_line.customer_note)
            line.note = ", ".join(note for note in notes if note) or line.note or False

    def _sr_kds_data(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.name,
            "qty": self.quantity,
            "cancelled": self.cancelled,
            "note": self.note or "",
        }


class PosPrepLine(models.Model):
    _inherit = "pos.prep.line"

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        self.env["sr.kds.ticket"]._sr_create_from_prep_lines(lines)
        return lines

    def write(self, vals):
        result = super().write(vals)
        if "cancelled" in vals or "quantity" in vals:
            self.env["sr.kds.ticket.line"].sudo().search(
                [("prep_line_id", "in", self.ids)]
            ).ticket_id._sr_notify()
        return result


class PosOrder(models.Model):
    _inherit = "pos.order"

    def _process_saved_order(self, draft):
        result = super()._process_saved_order(draft)
        if not draft:
            self._sr_kds_send_paid()
        return result

    def _sr_kds_send_paid(self):
        """An order paid without Send (takeaway, direct sale): Odoo keeps its kitchen
        changes in the browser when no kitchen printer is configured, so create the
        preparation order on the server, like Odoo does for self-order kiosks. Only
        quantities not yet sent are added."""
        for order in self:
            if order.state != "paid":
                continue
            if not order.config_id._sr_kds_stations():
                continue
            self.env["pos.prep.order"].sudo().update_last_order_change(order.sudo())
