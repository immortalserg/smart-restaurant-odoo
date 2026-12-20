/**
 * SmartRestaurant mode: layout of the old SmartRestaurant POS on top of Odoo's POS.
 * Dishes on the left, the cart on the right with − / + on every line, prices on
 * the tiles, the numpad hidden behind a button. Payment, tables, presets and
 * sessions stay Odoo's own.
 */
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { ProductCard } from "@point_of_sale/app/components/product_card/product_card";
import { Orderline } from "@point_of_sale/app/components/orderline/orderline";

function optionalService(name) {
    try {
        return useService(name);
    } catch {
        return null; // rendered outside the POS (e.g. a printed receipt)
    }
}

patch(ProductScreen.prototype, {
    get srMode() {
        return Boolean(this.pos.config.sr_mode);
    },
    srToggleNumpad() {
        this.pos.srShowNumpad = !this.pos.srShowNumpad;
    },
});

patch(ProductCard.prototype, {
    setup() {
        super.setup(...arguments);
        this.srPos = optionalService("pos");
    },
    get srPrice() {
        const pos = this.srPos;
        const product = this.props.product;
        if (!pos?.config?.sr_mode || this.props.isComboPopup || !product?.getTaxDetails) {
            return "";
        }
        try {
            const order = pos.getOrder();
            const details = product.getTaxDetails({
                overridedValues: {
                    pricelist: order?.pricelist_id || pos.config.pricelist_id,
                    fiscalPosition: order?.fiscal_position_id,
                },
            });
            const amount =
                pos.config.iface_tax_included === "total"
                    ? details.total_included
                    : details.total_excluded;
            return pos.formatCurrency(amount);
        } catch (error) {
            console.debug("SmartRestaurant: no tile price", error);
            return "";
        }
    },
});

patch(Orderline.prototype, {
    setup() {
        super.setup(...arguments);
        this.srPos = optionalService("pos");
        this.srDialog = optionalService("dialog");
    },
    get srQtyButtons() {
        const pos = this.srPos;
        const order = this.line.order_id;
        return Boolean(
            pos?.config?.sr_mode &&
                this.props.mode === "display" &&
                this.props.toRefund === undefined &&
                order &&
                order === pos.getOrder() &&
                !order.finalized &&
                this.line.qty > 0 &&
                !this.line.combo_parent_id
        );
    },
    srChangeQty(delta) {
        const line = this.line;
        const order = line.order_id;
        const quantity = line.getQuantity() + delta;
        if (quantity <= 0) {
            order.removeOrderline(line);
            return;
        }
        const error = line.setQuantity(quantity);
        if (error && typeof error === "object" && error.title && this.srDialog) {
            this.srDialog.add(AlertDialog, error);
        }
    },
});
