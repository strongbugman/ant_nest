"""setting module for your project"""

import logging
import os

import httpx

from ant_nest.exceptions import ExceptionFilter

# your ant`s class modules or packages
ANT_PACKAGES = ["ants"]
ANT_ENV = os.getenv("ANT_ENV", "development")


# httpx config, see httpx.Client.__init__ for more detail
HTTPX_CONFIG = {
    "timeout": 5.0,
    "follow_redirects": True,
    "max_redirects": 20,
    "limits": httpx.Limits(max_connections=10, max_keepalive_connections=2),
    "trust_env": True,
    "proxy": None,
    "auth": None,
    "headers": None,
    "cookies": None,
}


POOL_CONFIG = {
    "limit": 1,
}
REPORTER = {
    "slot": 60,
}


# ANT config
HTTP_RETRIES = 3
HTTP_RETRY_DELAY = 1

# logger config
logging.basicConfig(level=logging.INFO)
# filters on a logger ignore records from child loggers, so filter by handler
for handler in logging.getLogger().handlers:
    handler.addFilter(ExceptionFilter())
