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

**SmartRestaurant mode** (Point of Sale settings → PoS Interface): big photo tiles and
language flags in the top bar. A tap on a flag shows dish, category and modifier names
in that language at once, without reloading; the choice is kept per device. Order
lines, receipts and kitchen tickets stay in the cashier's language. The flags offer the
languages chosen in the settings (all active languages when empty).

License: MIT.
