"""Constants for the Tchin integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "tchin"

SCAN_INTERVAL: Final = timedelta(minutes=10)
REQUEST_TIMEOUT: Final = 20

API_PATH: Final = "/api/inventory"

LLM_API_ID: Final = "tchin"
LLM_API_NAME: Final = "Tchin"
LLM_TOOL_NAME: Final = "tchin_inventory"

# Most bottles returned by one tool call or action, to keep answers small.
MAX_RESULTS: Final = 100

SERVICE_GET_INVENTORY: Final = "get_inventory"
ATTR_QUERY: Final = "query"
ATTR_IN_STOCK_ONLY: Final = "in_stock_only"
ATTR_TO_BUY_ONLY: Final = "to_buy_only"
ATTR_TO_TASTE_ONLY: Final = "to_taste_only"

VERSION = "2026.12.1"
USER_AGENT = f"HomeAssistant-Tchin/{VERSION} (+https://github.com/marc3k18/ha-tchin)"
