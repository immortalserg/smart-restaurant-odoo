"""Menu data for guest screens and Home Assistant: dishes, categories, prices, photos."""

import hmac
import secrets

from odoo.tools.misc import format_amount

PARAM_TOKEN = "smart_restaurant_menu.token"
PARAM_PUBLIC = "smart_restaurant_menu.public"
IMAGE_SIZES = (128, 256, 512, 1024, 1920)


def generate_token(env):
    token = secrets.token_urlsafe(24)
    env["ir.config_parameter"].sudo().set_str(PARAM_TOKEN, token)
    return token


def token_ok(env, token):
    """True when the menu may be served for this request."""
    params = env["ir.config_parameter"].sudo()
    if params.get_bool(PARAM_PUBLIC):
        return True
    expected = params.get_str(PARAM_TOKEN)
    return bool(expected and token) and hmac.compare_digest(str(token), expected)


def menu_lang(env, lang):
    installed = {code for code, _name in env["res.lang"].get_installed()}
    if lang in installed:
        return lang
    company_lang = env.company.sudo().partner_id.lang
    return company_lang if company_lang in installed else "en_US"


def menu_products(env, category_ids=None):
    """Dishes shown on menus: sold in the POS, active, not ingredients."""
    Template = env["product.template"].sudo()
    domain = [("available_in_pos", "=", True), ("sale_ok", "=", True)]
    if "sr_is_ingredient" in Template._fields:
        domain.append(("sr_is_ingredient", "=", False))
    if category_ids:
        categories = env["pos.category"].sudo().search([("id", "child_of", list(category_ids))])
        domain.append(("pos_categ_ids", "in", categories.ids))
    return Template.search(domain)


def menu_categories(products):
    """POS categories of the products, with all their parents."""
    categories = products.pos_categ_ids
    for category in products.pos_categ_ids:
        parent = category.parent_id
        while parent:
            categories |= parent
            parent = parent.parent_id
    return categories


def is_menu_category(env, category_id):
    return category_id in menu_categories(menu_products(env)).ids


def _version(record):
    return int(record.write_date.timestamp()) if record.write_date else 0


def is_menu_product(env, product_id):
    return bool(menu_products(env).filtered(lambda p: p.id == product_id))


def _price_with_tax(product):
    taxes = product.taxes_id.filtered(lambda t: t.company_id in (False, product.env.company))
    if not taxes:
        return product.list_price
    result = taxes.compute_all(product.list_price, product=product)
    return result["total_included"]


def menu_data(env, lang, category_ids=None, token=None, image_size=512):
    """Menu as a JSON-serialisable dict, names in ``lang``."""
    lang = menu_lang(env, lang)
    env = env(context=dict(env.context, lang=lang))
    products = menu_products(env, category_ids).with_context(lang=lang)
    company = env.company.sudo()
    currency = company.currency_id
    categories = menu_categories(products)
    suffix = f"&token={token}" if token else ""
    dishes = []
    for product in products.sorted(lambda p: (p.pos_categ_ids[:1].sequence, p.name or "")):
        price = _price_with_tax(product)
        image = None
        if product.image_128:
            image = (
                f"/smartrestaurant/api/image/{product.id}/{image_size}"
                f"?v={_version(product)}{suffix}"
            )
        dishes.append(
            {
                "id": product.id,
                "name": product.name,
                "description": product.description_sale or "",
                "price": round(price, currency.decimal_places),
                "price_text": format_amount(env, price, currency, lang),
                "categories": product.pos_categ_ids.ids,
                "image": image,
            }
        )
    return {
        "lang": lang,
        "currency": currency.name,
        "company": company.name,
        "categories": [
            {
                "id": category.id,
                "name": category.with_context(lang=lang).name,
                "parent_id": category.parent_id.id or None,
                "sequence": category.sequence,
                "image": (
                    f"/smartrestaurant/api/category-image/{category.id}"
                    f"?v={_version(category)}{suffix}"
                )
                if category.sudo().image_128
                else None,
            }
            for category in categories.sorted(lambda c: (c.sequence, c.id))
        ],
        "dishes": dishes,
    }
