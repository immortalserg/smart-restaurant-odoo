/**
 * SmartRestaurant mode: language flags switch the names of dishes, categories and
 * modifiers on the cashier's screen. Names come from the loaded field sr_name_i18n.
 * Order lines (full_product_name), receipts and kitchen tickets keep the
 * cashier's language: they are built with the names temporarily set back.
 */
import { patch } from "@web/core/utils/patch";
import { user } from "@web/core/user";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";

const STORAGE_KEY = "smart_restaurant_pos.lang";
const MODELS = [
    "product.template",
    "product.product",
    "pos.category",
    "product.attribute",
    "product.template.attribute.value",
];

export const srLanguage = { base: null, current: null };
const namesCache = new Map();

function parseNames(text) {
    if (!text) {
        return null;
    }
    try {
        return JSON.parse(text);
    } catch {
        return null;
    }
}

function namesOf(record, model) {
    const source = model === "product.product" ? record.product_tmpl_id : record;
    if (!source) {
        return null;
    }
    const key = `${model === "product.product" ? "product.template" : model},${source.id}`;
    if (!namesCache.has(key)) {
        namesCache.set(key, parseNames(source.sr_name_i18n));
    }
    return namesCache.get(key);
}

function setName(record, name) {
    if (!name || record.name === name) {
        return;
    }
    const previous = record.name;
    record.name = name;
    if ("display_name" in record && record.display_name === previous) {
        record.display_name = name;
    }
}

export function applyLanguage(pos, lang) {
    for (const model of MODELS) {
        for (const record of pos.models[model]?.getAll() || []) {
            const names = namesOf(record, model);
            if (names) {
                setName(record, names[lang] || names[srLanguage.base]);
            }
        }
    }
    srLanguage.current = lang;
}

/** Run fn with the cashier-language names on the records of these order lines. */
export function withBaseNames(lines, fn) {
    if (!srLanguage.base || srLanguage.current === srLanguage.base) {
        return fn();
    }
    const touched = [];
    const visit = (record, model) => {
        const names = record && namesOf(record, model);
        const base = names && names[srLanguage.base];
        if (base && record.name !== base) {
            touched.push([record, record.name, record.display_name]);
            setName(record, base);
        }
    };
    for (const line of lines) {
        if (!line) {
            continue;
        }
        visit(line.product_id, "product.product");
        visit(line.product_id?.product_tmpl_id, "product.template");
        for (const value of line.attribute_value_ids || []) {
            visit(value, "product.template.attribute.value");
            visit(value.attribute_id, "product.attribute");
        }
    }
    try {
        return fn();
    } finally {
        for (const [record, name, displayName] of touched.reverse()) {
            record.name = name;
            if ("display_name" in record) {
                record.display_name = displayName;
            }
        }
    }
}

patch(PosStore.prototype, {
    async afterProcessServerData() {
        const result = await super.afterProcessServerData(...arguments);
        this.srInitLanguage();
        return result;
    },
    srInitLanguage() {
        const enabled = Boolean(this.config.sr_mode);
        document.body.classList.toggle("o_sr_mode", enabled);
        if (!enabled) {
            return;
        }
        srLanguage.base = user.context.lang || "en_US";
        srLanguage.current = srLanguage.base;
        let saved = null;
        try {
            saved = localStorage.getItem(STORAGE_KEY);
        } catch {
            saved = null;
        }
        const codes = this.srLanguages.map((lang) => lang.code);
        this.srSetLanguage(saved && codes.includes(saved) ? saved : srLanguage.base);
    },
    get srLanguages() {
        const configured = this.config.sr_language_ids || [];
        const langs = configured.length ? configured : this.models["res.lang"].getAll();
        return [...langs].sort((a, b) => (a.name || "").localeCompare(b.name || ""));
    },
    srSetLanguage(code) {
        applyLanguage(this, code);
        this.srLang = code;
        try {
            localStorage.setItem(STORAGE_KEY, code);
        } catch {
            // private mode or storage disabled: the choice lasts until reload
        }
    },
});

patch(PosOrderline.prototype, {
    setFullProductName() {
        return withBaseNames([this], () => super.setFullProductName(...arguments));
    },
});

patch(PosOrder.prototype, {
    dataMaker(prepOrPosLine) {
        const line = prepOrPosLine?.pos_order_line_id || prepOrPosLine;
        return withBaseNames([line], () => super.dataMaker(...arguments));
    },
});
