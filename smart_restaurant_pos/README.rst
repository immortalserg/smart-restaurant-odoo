===================
SmartRestaurant POS
===================

Dish modifiers in the Point of Sale, built from the recipes of SmartRestaurant Catalog.

* **Without**: the ingredients of a dish recipe (kit BoM) marked *Removable*.
* **Extras**: the paid extras of a dish, with their price.

They are Odoo's own product attributes (multi-checkbox, no variants), so the POS shows
them when a dish is chosen and they appear on the order line, the receipt, kitchen
tickets and the self-order kiosk. Values are linked to ingredients and keep the
ingredient names in every language. They are updated automatically when recipes,
extras or ingredient names change; Settings → SmartRestaurant → Point of Sale has a
"Rebuild modifiers" button. Other attributes of a dish are not touched.

**SmartRestaurant mode** (Point of Sale settings → PoS Interface), in the look of the old
SmartRestaurant POS: dishes on the left as white cards with photo and price, the cart on
the right with − / + on every line, the numpad hidden behind a button. A language list in
the top bar changes the cashier's language and reload the POS, so the interface, the
names of dishes, categories and modifiers and the receipts follow. The flags offer the
languages chosen in the settings (all active languages when empty). In this mode the
products, categories and attributes are always reloaded from the server when the POS
starts, so names never come from an outdated local cache. Payment, tables, presets and
sessions stay Odoo's own.

After a payment the confirmation screen shows, besides Odoo's "Amount Paid", what the
customer gave and the change to give back.

License: MIT.
