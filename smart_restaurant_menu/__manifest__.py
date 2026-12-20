{
    "name": "SmartRestaurant Menu Board",
    "version": "20.0.0.1.3",
    "category": "Sales/Point of Sale",
    "summary": "Menu screens for guests and a menu API (JSON, photos) for Home Assistant",
    "author": "immortalserg",
    "website": "https://github.com/immortalserg/smart-restaurant-odoo",
    "license": "Other OSI approved licence",
    "depends": ["smart_restaurant_base"],
    "data": [
        "views/res_config_settings_views.xml",
    ],
    "post_init_hook": "_post_init_hook",
}
