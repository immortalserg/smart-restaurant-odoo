=====================
SmartRestaurant Base
=====================

Restaurant roles shared by the SmartRestaurant modules: Cook, Cashier and Manager.
A combined cashier/cook employee gets both the Cook and Cashier groups.
The SmartRestaurant app opens a dashboard (client action
``smart_restaurant_base.dashboard``, model ``sr.dashboard``): kitchen counters and buttons
grouped by section, shown according to the user's rights. Other modules add buttons by
overriding ``_sr_dashboard_sections`` and counters by overriding ``_sr_dashboard_kpis``.

The setup wizard will be added to this module.
