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
Real-time updates, the pickup display and the POS status badges are planned, see
``docs/roadmap.md`` in the repository.

Configuration: Point of Sale > Configuration > Kitchen Stations.
