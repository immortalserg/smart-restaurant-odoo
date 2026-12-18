{
    "name": "SmartRestaurant POS",
    "version": "20.0.0.1.0",
    "category": "Sales/Point of Sale",
    "summary": "Dish modifiers in the POS built from recipes: Without (removable ingredients) "
    "and Extras (paid extras)",
    "author": "immortalserg",
    "website": "https://github.com/immortalserg/smart-restaurant-odoo",
    "license": "Other OSI approved licence",
    "depends": ["smart_restaurant_catalog", "point_of_sale"],
    "data": [
        "data/product_attribute_data.xml",
        "views/res_config_settings_views.xml",
    ],
    "post_init_hook": "_post_init_hook",
}
