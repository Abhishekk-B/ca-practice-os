"""Development settings for CA PracticeOS."""
from .base import *  # noqa: F401, F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
JWT_COOKIE_SECURE = False
