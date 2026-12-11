"""Tchin: the home bar inventory, as sensors and as a tool for Assist."""

from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_API_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, llm
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import UpdateFailed
import probatio as vol

from .api import TchinClient
from .const import (
    ATTR_IN_STOCK_ONLY,
    ATTR_QUERY,
    ATTR_TO_BUY_ONLY,
    ATTR_TO_TASTE_ONLY,
    DOMAIN,
    SERVICE_GET_INVENTORY,
)
from .coordinator import TchinConfigEntry, TchinCoordinator
from .inventory import search
from .llm_api import TchinLLMApi

PLATFORMS = [Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

GET_INVENTORY_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_QUERY): cv.string,
        vol.Optional(ATTR_IN_STOCK_ONLY, default=True): cv.boolean,
        vol.Optional(ATTR_TO_BUY_ONLY, default=False): cv.boolean,
        vol.Optional(ATTR_TO_TASTE_ONLY, default=False): cv.boolean,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the get_inventory action."""

    async def _async_get_inventory(call: ServiceCall) -> ServiceResponse:
        entries: list[TchinConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
        try:
            inventory, stale = await entries[0].runtime_data.async_get_fresh()
        except UpdateFailed as err:
            raise HomeAssistantError(str(err)) from err
        result: dict[str, Any] = search(
            inventory,
            call.data.get(ATTR_QUERY),
            in_stock_only=call.data[ATTR_IN_STOCK_ONLY],
            to_buy_only=call.data[ATTR_TO_BUY_ONLY],
            to_taste_only=call.data[ATTR_TO_TASTE_ONLY],
        )
        if stale:
            result["stale"] = True
        return result

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_INVENTORY,
        _async_get_inventory,
        schema=GET_INVENTORY_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TchinConfigEntry) -> bool:
    """Connect to the Tchin server, then add the sensors and the Assist API."""
    client = TchinClient(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_API_TOKEN])
    coordinator = TchinCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    entry.async_on_unload(llm.async_register_api(hass, TchinLLMApi(hass, entry)))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TchinConfigEntry) -> bool:
    """Remove the sensors and the Assist API."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
