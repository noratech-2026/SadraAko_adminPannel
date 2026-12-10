import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-not-a-secret")

from .base import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]
CORE_API_URL = "http://core.test/api/internal/v1"
# Same Redis service as the running stack, on its own database number; cleared before each test.
CACHES["default"]["LOCATION"] = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/14")  # noqa: F405
CACHES["default"]["KEY_PREFIX"] = "sa-admin-test"  # noqa: F405
