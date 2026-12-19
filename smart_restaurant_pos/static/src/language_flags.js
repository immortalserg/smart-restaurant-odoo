import { Component } from "@odoo/owl";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { patch } from "@web/core/utils/patch";
import { Navbar } from "@point_of_sale/app/components/navbar/navbar";

/** Language list in the POS top bar: the current language with its flag, the others in a menu. */
export class SrLanguageSelect extends Component {
    static template = "smart_restaurant_pos.LanguageSelect";
    static components = { Dropdown, DropdownItem };

    setup() {
        this.pos = usePos();
    }

    get languages() {
        return this.pos.srLanguages;
    }

    get current() {
        return this.languages.find((lang) => lang.code === this.pos.srLang) || this.languages[0];
    }

    label(lang) {
        return (lang?.code || "").split("_")[0].toUpperCase();
    }

    select(lang) {
        this.pos.srSetLanguage(lang.code);
    }
}

Navbar.components = { ...Navbar.components, SrLanguageSelect };

patch(Navbar.prototype, {
    get srShowLanguages() {
        return Boolean(this.pos.config.sr_mode) && this.pos.srLanguages.length > 1;
    },
});
