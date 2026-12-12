"""Meridian by Mountain Wave — Official Python SDK & AI Agent Connectors.

Universal Public Intelligence API covering 574.8M+ Tier-A public-domain & open-government
records across 17 connected verticals. Provenance & license clearances:
https://meridian.mountainwave.ai/trust
"""

from .client import (
    DEFAULT_BASE_URL,
    MCP_ENDPOINT_URL,
    TRUST_CENTER_URL,
    AsyncMeridianClient,
    MeridianClient,
    __version__,
)
from .exceptions import (
    MeridianAPIError,
    MeridianAuthError,
    MeridianError,
    MeridianPaymentRequiredError,
    MeridianRateLimitError,
)
from .geojson import records_to_geojson

__all__ = [
    "AsyncMeridianClient",
    "DEFAULT_BASE_URL",
    "MCP_ENDPOINT_URL",
    "MeridianAPIError",
    "MeridianAuthError",
    "MeridianClient",
    "MeridianError",
    "MeridianPaymentRequiredError",
    "MeridianRateLimitError",
    "TRUST_CENTER_URL",
    "__version__",
    "records_to_geojson",
]
