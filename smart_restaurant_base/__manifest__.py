{
    "name": "SmartRestaurant Base",
    "version": "20.0.0.2.1",
    "category": "Sales/Point of Sale",
    "summary": "SmartRestaurant app: restaurant roles, menu and settings in one place",
    "author": "immortalserg",
    "website": "https://github.com/immortalserg/smart-restaurant-odoo",
    "license": "Other OSI approved licence",
    "depends": ["pos_restaurant"],
    "data": [
        "security/smart_restaurant_security.xml",
        "views/menus.xml",
        "views/res_config_settings_views.xml",
        "data/onboarding.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "smart_restaurant_base/static/src/dashboard/**/*",
        ],
    },
    "application": True,
}
