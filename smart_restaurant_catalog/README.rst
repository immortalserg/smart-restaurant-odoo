=========================
SmartRestaurant Catalog
=========================

Ingredients, dishes and recipes for SmartRestaurant.

* **Ingredients**: stored products marked as ingredients (not sold in the POS).
* **Recipes**: kit bills of materials (selling a dish consumes its ingredients);
  recipe lines can be marked *removable*. **Paid extras** are kept per dish.
* **Import / Export**: one Excel (sheets Ingredients, Dishes, Recipes) or JSON file
  with preview: new / changed / unchanged / errors, then apply. Existing products are
  matched by Reference, otherwise by name. Units: kg, g, L, ml, Units (also кг, г,
  л, мл, шт).
* **Upload Photos**: many images or a ZIP; files are matched to products by name in
  any active language or by Reference, with suggestions for similar names and manual
  choice before saving. Pictures of POS categories are supported too.
* **Photo Folder**: pictures put into a server folder (default
  ``/share/smartrestaurant/photos`` with ``dishes``, ``ingredients``, ``categories``;
  in Home Assistant reachable over Samba) are saved by "Sync now" or automatically
  every N minutes. New and changed files only; a list shows what was saved and what
  needs a manual choice, which is remembered.

Menu: SmartRestaurant > Catalog.
