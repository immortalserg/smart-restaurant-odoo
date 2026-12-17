{
    "name": "SmartRestaurant Catalog",
    "version": "20.0.0.1.0",
    "category": "Sales/Point of Sale",
    "summary": "Ingredients, dishes and recipes: import/export (XLSX, JSON) and bulk photos",
    "author": "immortalserg",
    "website": "https://github.com/immortalserg/smart-restaurant-odoo",
    "license": "Other OSI approved licence",
    "depends": ["smart_restaurant_base", "mrp"],
    "external_dependencies": {"python": ["openpyxl", "xlsxwriter"]},
    "data": [
        "security/ir.access.csv",
        "views/product_views.xml",
        "views/catalog_import_views.xml",
        "views/catalog_export_views.xml",
        "views/photo_upload_views.xml",
        "views/menus.xml",
    ],
}
