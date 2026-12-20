{
    "name": "SmartRestaurant POS",
    "version": "20.0.0.5.0",
    "category": "Sales/Point of Sale",
    "summary": "Dish modifiers from recipes (Without / Extras) and a SmartRestaurant mode of "
    "the POS: big photo tiles and language flags",
    "author": "immortalserg",
    "website": "https://github.com/immortalserg/smart-restaurant-odoo",
    "license": "Other OSI approved licence",
    "depends": ["smart_restaurant_catalog", "point_of_sale"],
    "data": [
        "data/product_attribute_data.xml",
        "data/order_types_data.xml",
        "views/res_config_settings_views.xml",
        "views/pos_config_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "smart_restaurant_pos/static/src/**/*",
        ],
    },
    "post_init_hook": "_post_init_hook",
}
