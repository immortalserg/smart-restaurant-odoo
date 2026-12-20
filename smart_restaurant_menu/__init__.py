from . import controllers, models
from .models.menu import generate_token


def _post_init_hook(env):
    generate_token(env)
