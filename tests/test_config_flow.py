"""Tests for the config flow."""

import aiohttp
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tchin.const import DOMAIN

from .conftest import API_URL, INVENTORY, TOKEN, URL, setup_entry


async def test_user_flow(hass: HomeAssistant, mock_api: AiohttpClientMocker) -> None:
    """A working URL and token create the entry, with the URL cleaned up."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "tchin.example.com/", CONF_API_TOKEN: TOKEN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Tchin"
    assert result["data"] == {CONF_URL: URL, CONF_API_TOKEN: TOKEN}
    assert result["result"].unique_id == URL


@pytest.mark.parametrize(
    ("status", "url", "errors"),
    [
        (401, URL, {CONF_API_TOKEN: "invalid_auth"}),
        (404, URL, {"base": "api_disabled"}),
        (429, URL, {"base": "rate_limited"}),
        (500, URL, {"base": "cannot_connect"}),
        (200, "ftp://tchin.example.com", {CONF_URL: "invalid_url"}),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: int, url: str, errors: dict
) -> None:
    """Errors are shown on the form, and the flow can recover."""
    aioclient_mock.get(API_URL, status=status, json=INVENTORY)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: url, CONF_API_TOKEN: TOKEN})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, json=INVENTORY)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_API_TOKEN: TOKEN})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_single_instance(
    hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """Only one Tchin can be added."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_reauth(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry) -> None:
    """A refused token asks for a new one."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    await setup_entry(hass, config_entry)
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, status=401)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_TOKEN: "wrong" * 8})
    assert result["errors"] == {CONF_API_TOKEN: "invalid_auth"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, json=INVENTORY)
    new_token = "f" * 64
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_TOKEN: new_token})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_API_TOKEN] == new_token


async def test_reconfigure(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """The URL and token can be changed."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    await setup_entry(hass, config_entry)
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"

    aioclient_mock.get("http://nope/api/inventory", exc=aiohttp.ClientError())
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "http://nope", CONF_API_TOKEN: TOKEN}
    )
    assert result["errors"] == {"base": "cannot_connect"}

    new_url = "https://bar.example.com"
    aioclient_mock.get(f"{new_url}/api/inventory", json=INVENTORY)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: new_url + "/", CONF_API_TOKEN: TOKEN}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data[CONF_URL] == new_url
    assert config_entry.unique_id == new_url
