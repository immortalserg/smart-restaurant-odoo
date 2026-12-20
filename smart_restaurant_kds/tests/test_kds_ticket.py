import json
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestKdsTicket(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Station = cls.env["sr.kds.station"]
        Station.with_context(active_test=False).search([]).unlink()
        Category = cls.env["pos.category"]
        cls.food = Category.create({"name": "SR T Food"})
        cls.drinks = Category.create({"name": "SR T Drinks"})
        cls.roll = cls.env["product.product"].create(
            {"name": "SR Roll", "available_in_pos": True, "pos_categ_ids": [(6, 0, cls.food.ids)]}
        )
        cls.lassi = cls.env["product.product"].create(
            {
                "name": "SR Lassi",
                "available_in_pos": True,
                "pos_categ_ids": [(6, 0, cls.drinks.ids)],
            }
        )
        cls.config = cls.env["pos.config"].create({"name": "SR KDS POS"})
        cls.kitchen = Station.create(
            {"name": "SR Kitchen", "pos_category_ids": [(6, 0, cls.food.ids)]}
        )
        cls.bar = Station.create({"name": "SR Bar", "pos_category_ids": [(6, 0, cls.drinks.ids)]})
        cls.config.open_ui()
        cls.session = cls.config.current_session_id
        cls.order = cls.env["pos.order"].create(
            {
                "session_id": cls.session.id,
                "config_id": cls.config.id,
                "floating_order_name": "Anna",
                "amount_tax": 0,
                "amount_total": 12,
                "amount_paid": 0,
                "amount_return": 0,
                "lines": [
                    (0, 0, cls._line(cls.roll, 2, "SR Roll (Without Onion)")),
                    (0, 0, cls._line(cls.lassi, 1, "SR Lassi")),
                ],
            }
        )
        cook = cls.env["res.users"].create(
            {
                "name": "SR Cook",
                "login": "sr_kds_cook",
                "group_ids": [(6, 0, [cls.env.ref("smart_restaurant_base.group_cook").id])],
            }
        )
        cls.cook = cook
        cls.stranger = cls.env["res.users"].create(
            {
                "name": "SR Stranger",
                "login": "sr_kds_stranger",
                "group_ids": [(6, 0, [cls.env.ref("base.group_user").id])],
            }
        )

    @classmethod
    def _line(cls, product, qty, name):
        return {
            "product_id": product.id,
            "qty": qty,
            "price_unit": 4,
            "price_subtotal": 4 * qty,
            "price_subtotal_incl": 4 * qty,
            "full_product_name": name,
            "note": json.dumps([{"text": "spicy", "colorIndex": 0}]) if qty > 1 else False,
        }

    def _send(self):
        """What the POS does with Send: a preparation order with the new lines."""
        prep = self.env["pos.prep.order"].create({"pos_order_id": self.order.id})
        for line in self.order.lines:
            self.env["pos.prep.line"].create(
                {
                    "prep_order_id": prep.id,
                    "pos_order_line_id": line.id,
                    "product_id": line.product_id.id,
                    "quantity": line.qty,
                }
            )
        return self.env["sr.kds.ticket"].search([("prep_order_id", "=", prep.id)])

    def test_kds_off_sends_nothing(self):
        self.env["res.config.settings"].create({"sr_kds_enabled": False}).execute()
        self.config.invalidate_recordset(["sr_kds_category_ids_json"])
        self.assertEqual(json.loads(self.config.sr_kds_category_ids_json), [])
        self.assertFalse(self._send())
        self.assertEqual(self.env["sr.kds.ticket"].sr_pos_status(self.config.id), [])
        data = self.env["sr.dashboard"].with_user(self.cook).get_dashboard()
        self.assertNotIn("kitchen", [section["key"] for section in data["sections"]])
        self.assertFalse(data["kpis"])
        self.env["res.config.settings"].create({"sr_kds_enabled": True}).execute()
        self.config.invalidate_recordset(["sr_kds_category_ids_json"])
        self.assertTrue(json.loads(self.config.sr_kds_category_ids_json))

    def test_categories_for_the_pos(self):
        ids = json.loads(self.config.sr_kds_category_ids_json)
        self.assertEqual(set(ids), {self.food.id, self.drinks.id})
        self.env["sr.kds.station"].create({"name": "SR Expo"})
        self.config.invalidate_recordset(["sr_kds_category_ids_json"])
        ids = json.loads(self.config.sr_kds_category_ids_json)
        self.assertTrue(set(self.env["pos.category"].search([]).ids) <= set(ids))
        other = self.env["pos.config"].create({"name": "SR other"})
        self.env["sr.kds.station"].search([]).write({"pos_config_ids": [(6, 0, other.ids)]})
        self.config.invalidate_recordset(["sr_kds_category_ids_json"])
        self.assertEqual(json.loads(self.config.sr_kds_category_ids_json), [])

    def test_tickets_per_station(self):
        tickets = self._send()
        self.assertEqual(tickets.station_id, self.kitchen | self.bar)
        kitchen = tickets.filtered(lambda t: t.station_id == self.kitchen)
        self.assertEqual(kitchen.number, self.order.tracking_number or self.order.name)
        self.assertEqual(kitchen.customer_name, "Anna")
        self.assertEqual(kitchen.state, "new")
        data = kitchen._sr_kds_data()[0]
        self.assertEqual(data["lines"][0]["name"], "SR Roll (Without Onion)")
        self.assertEqual(data["lines"][0]["qty"], 2)
        self.assertEqual(data["lines"][0]["note"], "spicy")
        bar = tickets - kitchen
        self.assertEqual(bar.line_ids.name, "SR Lassi")

    def test_cancellation_shows_on_ticket(self):
        tickets = self._send()
        line = tickets.line_ids.filtered(lambda rec: rec.product_id == self.roll)
        line.prep_line_id.cancelled = 1
        self.assertEqual(line._sr_kds_data()["cancelled"], 1)

    def test_add_on_order_is_a_new_ticket(self):
        first = self._send()
        second = self._send()
        self.assertFalse(first & second)
        self.assertEqual(len(second), 2)

    def test_states_record_user_and_time(self):
        ticket = self._send().filtered(lambda t: t.station_id == self.kitchen)
        ticket.with_user(self.cook).action_next()
        self.assertEqual(ticket.state, "preparing")
        self.assertEqual(ticket.preparing_uid, self.cook)
        self.assertTrue(ticket.preparing_date)
        ticket.with_user(self.cook).action_next()
        ticket.with_user(self.cook).action_next()
        self.assertEqual(ticket.state, "done")
        self.assertTrue(ticket.ready_date and ticket.done_date)
        ticket.with_user(self.cook).action_set_state("ready")
        self.assertEqual(ticket.state, "ready")
        with self.assertRaises(AccessError):
            ticket.with_user(self.stranger).action_next()

    def test_no_station_no_ticket(self):
        self.env["sr.kds.station"].search([]).unlink()
        self.assertFalse(self._send())

    def test_paid_without_send_reaches_the_kitchen(self):
        self.order.state = "paid"
        self.order._sr_kds_send_paid()
        tickets = self.env["sr.kds.ticket"].search([("pos_order_id", "=", self.order.id)])
        self.assertEqual(tickets.station_id, self.kitchen | self.bar)
        # paying again (or after Send) adds nothing
        self.order._sr_kds_send_paid()
        again = self.env["sr.kds.ticket"].search([("pos_order_id", "=", self.order.id)])
        self.assertEqual(again, tickets)

    def test_paid_after_send_adds_nothing(self):
        sent = self._send()
        self.order.state = "paid"
        self.order._sr_kds_send_paid()
        tickets = self.env["sr.kds.ticket"].search([("pos_order_id", "=", self.order.id)])
        self.assertEqual(tickets, sent)

    def test_notifications_and_pos_status(self):
        Bus = type(self.env["bus.bus"])
        with patch.object(Bus, "_sendone", autospec=True) as sendone:
            tickets = self._send()
        token = self.env["sr.kds.ticket"]._sr_bus_token()
        sent = [(call.args[1], call.args[2]) for call in sendone.call_args_list]
        self.assertIn((token, "sr_kds_update"), sent, "kitchen screens are told")
        pos_type = f"{self.config.access_token}-SR_KDS"
        self.assertIn((self.config.access_token, pos_type), sent, "the POS is told")
        status = self.env["sr.kds.ticket"].sr_pos_status(self.config.id)
        self.assertEqual({row["id"] for row in status}, set(tickets.ids))
        self.assertEqual(status[0]["order_id"], self.order.id)
        kitchen = tickets.filtered(lambda t: t.station_id == self.kitchen)
        kitchen.with_user(self.cook).action_set_state("done")
        status = self.env["sr.kds.ticket"].sr_pos_status(self.config.id)
        done = [row for row in status if row["id"] == kitchen.id]
        self.assertEqual(done[0]["state"], "done", "kept a moment so the POS sees it")


@tagged("post_install", "-at_install")
class TestKdsDashboard(TransactionCase):
    def test_cook_gets_station_screens_and_counters(self):
        self.env["sr.kds.station"].search([]).unlink()
        grill = self.env["sr.kds.station"].create({"name": "SR Grill"})
        self.env["sr.kds.station"].create({"name": "SR Bar"})
        cook = self.env["res.users"].create(
            {
                "name": "sr_dash_kds_cook",
                "login": "sr_dash_kds_cook",
                "group_ids": [(6, 0, [self.env.ref("smart_restaurant_base.group_cook").id])],
            }
        )
        data = self.env["sr.dashboard"].with_user(cook).get_dashboard()
        sections = {s["key"]: s["items"] for s in data["sections"]}
        urls = [i.get("url") for i in sections["kitchen"]]
        self.assertIn(f"/smartrestaurant/kds?station={grill.id}", urls)
        self.assertIn("/smartrestaurant/kds?station=all", urls)
        labels = {i["label"] for i in sections["kitchen"]}
        self.assertIn("Kitchen tickets", labels)
        self.assertNotIn("Kitchen stations", labels)  # managers only
        self.assertEqual(len(data["kpis"]), 4)
        self.assertNotIn("screens", sections)  # the menu token is not for cooks
