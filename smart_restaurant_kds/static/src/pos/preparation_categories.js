/**
 * Kitchen Stations decide which POS categories go to the kitchen, like the categories
 * of a kitchen printer. With them the restaurant POS shows the Send button and creates
 * preparation orders (also at payment), which become kitchen tickets.
 */
import { patch } from "@web/core/utils/patch";
import { PosConfig } from "@point_of_sale/app/models/pos_config";

patch(PosConfig.prototype, {
    get preparationCategories() {
        const categories = super.preparationCategories;
        let ids = [];
        try {
            ids = JSON.parse(this.sr_kds_category_ids_json || "[]");
        } catch {
            ids = [];
        }
        for (const id of ids) {
            categories.add(id);
        }
        return categories;
    },
});
