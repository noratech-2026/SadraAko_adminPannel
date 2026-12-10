from .base import *  # noqa: F403

DEBUG = True

# Static files are served by runserver in dev; make browsers revalidate them (see the middleware docstring).
MIDDLEWARE = ["apps.console.devstatic.NoCacheStaticMiddleware", *MIDDLEWARE]  # noqa: F405
