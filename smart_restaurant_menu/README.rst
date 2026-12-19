============================
SmartRestaurant Menu Board
============================

Menu screens for guests and a menu API for Home Assistant.

* ``/smartrestaurant/menu-board?token=...`` — full-screen menu: photos, names, prices
  (taxes included), descriptions, grouped by POS category. Updates by itself, rotates
  languages (``langs=ru_RU,fr_FR``, ``rotate=20``), scrolls slowly when the menu is
  taller than the screen. Options: ``categories``, ``columns``, ``theme=light``,
  ``photos=0``, ``descriptions=0``, ``title``, ``refresh``, ``size``.
* ``/smartrestaurant/api/menu?token=...&lang=ru_RU`` — the same menu as JSON.
* ``/smartrestaurant/api/image/<id>/<size>?token=...`` — dish photo (128, 256, 512,
  1024, 1920 px), cached.

The token is shown in SmartRestaurant > Configuration > Settings > Menu screens. It
gives access to the menu only. "Menu without token" is for a trusted local network.
