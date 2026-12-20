"""Setting "Order types: eat here / takeaway": Odoo presets on every point of sale.

A system parameter, not a res.company field: a new res.company column breaks every page
(login included) until the module is upgraded.
"""

PARAM_ORDER_TYPES = "smart_restaurant_pos.order_types"
PRESET_HERE = "smart_restaurant_pos.preset_eat_here"
PRESET_TAKEAWAY = "smart_restaurant_pos.preset_takeaway"


def order_types_enabled(env):
    return env["ir.config_parameter"].sudo().get_bool(PARAM_ORDER_TYPES)


def apply_order_types(configs, enabled):
    """Set the presets "Eat here" / "Takeaway" on these points of sale, or remove them."""
    env = configs.env
    here = env.ref(PRESET_HERE)
    presets = here | env.ref(PRESET_TAKEAWAY)
    configs = configs.sudo()
    if enabled:
        configs.write(
            {
                "use_presets": True,
                "default_preset_id": here.id,
                "available_preset_ids": [(6, 0, presets.ids)],
            }
        )
    else:
        # Only undo what this setting did: configs with exactly our presets.
        configs.filtered(
            lambda config: config.use_presets and config.available_preset_ids == presets
        ).write({"use_presets": False})
