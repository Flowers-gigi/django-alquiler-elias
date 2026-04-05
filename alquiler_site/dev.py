from .base import *  # noqa: F403


DEBUG = env_bool("DJANGO_DEBUG", default=True)

ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
