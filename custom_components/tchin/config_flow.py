"""Config flow for Tchin: server URL and API token."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
import probatio as vol

from .api import (
    TchinApiDisabledError,
    TchinAuthError,
    TchinClient,
    TchinConnectionError,
    TchinRateLimitError,
    normalize_url,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class TchinConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a Tchin server."""

    VERSION = 1

    async def _async_check(self, url: str, token: str) -> tuple[str, dict[str, Any] | None, dict[str, str]]:
        """Try the API. Returns (normalized URL, inventory or None, errors)."""
        try:
            url = normalize_url(url)
        except ValueError:
            return url, None, {CONF_URL: "invalid_url"}
        client = TchinClient(async_get_clientsession(self.hass), url, token)
        try:
            return url, await client.async_get_inventory(), {}
        except TchinAuthError:
            return url, None, {CONF_API_TOKEN: "invalid_auth"}
        except TchinApiDisabledError:
            return url, None, {"base": "api_disabled"}
        except TchinRateLimitError:
            return url, None, {"base": "rate_limited"}
        except TchinConnectionError as err:
            _LOGGER.debug("Cannot reach %s: %s", url, err)
            return url, None, {"base": "cannot_connect"}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the server URL and the token."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url, inventory, errors = await self._async_check(user_input[CONF_URL], user_input[CONF_API_TOKEN])
            if inventory is not None:
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Tchin", data={CONF_URL: url, CONF_API_TOKEN: user_input[CONF_API_TOKEN]}
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_URL): URL_SELECTOR, vol.Required(CONF_API_TOKEN): TOKEN_SELECTOR}),
                user_input,
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The token was refused: ask for a new one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the new token."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            _, inventory, errors = await self._async_check(entry.data[CONF_URL], user_input[CONF_API_TOKEN])
            if inventory is not None:
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_TOKEN): TOKEN_SELECTOR}),
            description_placeholders={"url": entry.data[CONF_URL]},
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the URL or the token."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            url, inventory, errors = await self._async_check(user_input[CONF_URL], user_input[CONF_API_TOKEN])
            if inventory is not None:
                await self.async_set_unique_id(url)
                return self.async_update_reload_and_abort(
                    entry, unique_id=url, data={CONF_URL: url, CONF_API_TOKEN: user_input[CONF_API_TOKEN]}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_URL): URL_SELECTOR, vol.Required(CONF_API_TOKEN): TOKEN_SELECTOR}),
                user_input or {CONF_URL: entry.data[CONF_URL]},
            ),
            errors=errors,
        )
