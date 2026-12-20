{
    "name": "SmartRestaurant Auto Translate",
    "version": "20.0.0.1.2",
    "category": "Sales/Point of Sale",
    "summary": "Automatic translation of restaurant names through LibreTranslate",
    "author": "immortalserg",
    "website": "https://github.com/immortalserg/smart-restaurant-odoo",
    "license": "Other OSI approved licence",
    "depends": ["smart_restaurant_kds"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/ir.access.csv",
        "data/ir_cron_data.xml",
        "views/translate_job_views.xml",
        "views/res_config_settings_views.xml",
    ],
}
