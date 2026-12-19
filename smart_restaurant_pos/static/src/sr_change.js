/** Payment done screen: besides the amount paid, show what the customer gave and the change. */
import { patch } from "@web/core/utils/patch";
import { FeedbackScreen } from "@point_of_sale/app/screens/feedback_screen/feedback_screen";

patch(FeedbackScreen.prototype, {
    get srChange() {
        const order = this.currentOrder;
        if (!order || order.currency.isZero(order.change)) {
            return null;
        }
        return {
            received: order.formatAmountInCurrency(order.amountPaid, order.orderCurrency),
            change: order.formatAmountInCurrency(Math.abs(order.change), order.orderCurrency),
        };
    },
});
