import { Component } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { patch } from "@web/core/utils/patch";
import { Navbar } from "@point_of_sale/app/components/navbar/navbar";

export class SrLanguageFlags extends Component {
    static template = "smart_restaurant_pos.LanguageFlags";

    setup() {
        this.pos = usePos();
    }

    get languages() {
        return this.pos.srLanguages;
    }

    label(lang) {
        return (lang.code || "").split("_")[0].toUpperCase();
    }

    select(lang) {
        this.pos.srSetLanguage(lang.code);
    }
}

Navbar.components = { ...Navbar.components, SrLanguageFlags };

patch(Navbar.prototype, {
    get srShowFlags() {
        return Boolean(this.pos.config.sr_mode) && this.pos.srLanguages.length > 1;
    },
});
