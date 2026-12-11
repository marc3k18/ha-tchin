"""Keep the Tchin inventory up to date."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TchinApiDisabledError, TchinAuthError, TchinClient, TchinError, TchinRateLimitError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type TchinConfigEntry = ConfigEntry[TchinCoordinator]


class TchinCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch the whole inventory every few minutes, and on demand for Assist."""

    config_entry: TchinConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TchinConfigEntry, client: TchinClient) -> None:
        """Set up the coordinator."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.async_get_inventory()
        except TchinAuthError as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
        except TchinApiDisabledError as err:
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="api_disabled") from err
        except TchinRateLimitError as err:
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="rate_limited") from err
        except TchinError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": str(err)},
            ) from err

    async def async_get_fresh(self) -> tuple[dict[str, Any], bool]:
        """Refresh now and return (inventory, stale). Stale is True when the refresh failed and older data is used.

        Raises UpdateFailed when there is no data at all.
        """
        await self.async_refresh()
        if self.data is None:
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="no_data")
        return self.data, not self.last_update_success
