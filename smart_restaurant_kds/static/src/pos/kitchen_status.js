/**
 * Kitchen status in the POS: tickets of the kitchen screen come back over Odoo's bus
 * (notification SR_KDS on the POS channel). A toast and a sound when an order is
 * ready, the status of the current order above the cart, badges on the tables.
 */
import { Component } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";

const RANK = { new: 0, preparing: 1, ready: 2, done: 3 };

patch(PosStore.prototype, {
    async afterProcessServerData() {
        const result = await super.afterProcessServerData(...arguments);
        this.srKds = {};
        if (this.srKdsEnabled) {
            this.data.connectWebSocket("SR_KDS", (tickets) => this.srKdsReceive(tickets, true));
            this.srKdsLoad();
        }
        return result;
    },
    get srKdsEnabled() {
        const json = this.config.sr_kds_category_ids_json;
        return Boolean(json && json !== "[]");
    },
    async srKdsLoad() {
        try {
            const tickets = await this.data.call("sr.kds.ticket", "sr_pos_status", [this.config.id]);
            this.srKdsReceive(tickets, false);
        } catch (error) {
            console.warn("SmartRestaurant: kitchen status not loaded", error);
        }
    },
    srKdsReceive(tickets, live) {
        const next = { ...this.srKds };
        for (const ticket of tickets || []) {
            const previous = next[ticket.id];
            next[ticket.id] = ticket;
            if (live && ticket.state === "ready" && previous?.state !== "ready") {
                this.srKdsAnnounce(ticket);
            }
        }
        this.srKds = next;
    },
    srKdsAnnounce(ticket) {
        const where = ticket.table_id
            ? _t("table %s", this.models["restaurant.table"]?.get(ticket.table_id)?.table_number ?? "")
            : "";
        const text = where
            ? _t("Order %(number)s is ready — %(where)s", { number: ticket.number, where })
            : _t("Order %(number)s is ready", { number: ticket.number });
        this.notification.add(text, { type: "success", sticky: false });
        try {
            this.sound?.play("new-message");
        } catch {
            // no sound
        }
    },
    srKdsTicketsOf(order) {
        if (!order || !this.srKds) {
            return [];
        }
        return Object.values(this.srKds)
            .filter(
                (t) =>
                    t.state !== "done" &&
                    ((Number.isInteger(order.id) && t.order_id === order.id) ||
                        (order.uuid && t.order_uuid === order.uuid))
            )
            .sort((a, b) => a.id - b.id);
    },
    /** The least advanced state among the open tickets of a table, for its badge. */
    srKdsTableState(table) {
        if (!table || !this.srKds) {
            return null;
        }
        let state = null;
        for (const ticket of Object.values(this.srKds)) {
            if (ticket.table_id !== table.id || ticket.state === "done") {
                continue;
            }
            if (state === null || RANK[ticket.state] < RANK[state]) {
                state = ticket.state;
            }
        }
        return state;
    },
    srKdsLabel(state) {
        return {
            new: _t("In the kitchen"),
            preparing: _t("Preparing"),
            ready: _t("Ready"),
        }[state];
    },
    async srKdsHandOver(ticket) {
        await this.data.call("sr.kds.ticket", "action_set_state", [[ticket.id], "done"]);
        this.srKdsReceive([{ ...ticket, state: "done" }], false);
    },
});

export class SrKitchenStatus extends Component {
    static template = "smart_restaurant_kds.KitchenStatus";

    setup() {
        this.pos = usePos();
    }

    get tickets() {
        return this.pos.srKdsTicketsOf(this.pos.getOrder());
    }

    handOver(ticket) {
        this.pos.srKdsHandOver(ticket);
    }
}

ProductScreen.components = { ...ProductScreen.components, SrKitchenStatus };
