from . import models


def _post_init_hook(env):
    env["product.template"]._sr_sync_all_modifiers()
