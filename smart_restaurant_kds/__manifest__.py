{
    "name": "SmartRestaurant KDS",
    "version": "20.0.0.5.0",
    "category": "Sales/Point of Sale",
    "summary": "Kitchen display system for Odoo Point of Sale (Community)",
    "author": "immortalserg",
    "website": "https://github.com/immortalserg/smart-restaurant-odoo",
    "license": "Other OSI approved licence",
    "depends": ["smart_restaurant_base"],
    "data": [
        "security/ir.access.csv",
        "data/kds_data.xml",
        "views/kds_station_views.xml",
        "views/kds_ticket_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "smart_restaurant_kds/static/src/pos/**/*",
        ],
    },
    "application": True,
}
