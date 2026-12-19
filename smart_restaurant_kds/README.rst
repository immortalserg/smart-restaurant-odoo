====================
SmartRestaurant KDS
====================

Kitchen display system for Odoo 20 Community Point of Sale.

Kitchen stations (kitchen, bar, grill) route dishes by POS category and point of sale.
They also decide which POS categories go to the kitchen, so the restaurant POS shows
the **Send** button without a kitchen printer. Every preparation order of Odoo (Send, or
payment of an order that was not sent) becomes a ticket per station. The kitchen screen
``/smartrestaurant/kds`` (SmartRestaurant > Kitchen > Kitchen Screen) shows them in three
columns (new, preparing, ready) with timers; the history is in Kitchen Tickets.
The kitchen screen and the POS are updated in real time over Odoo's bus: the POS shows
a notification when an order is ready, the kitchen status above the cart with a "Handed
over" button, and a badge on the tables. The pickup display is planned, see
``docs/roadmap.md`` in the repository.

Configuration: Point of Sale > Configuration > Kitchen Stations.
