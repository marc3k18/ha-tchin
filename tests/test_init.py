"""Tests for setup, sensors, the Assist API, the action and diagnostics."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_API_TOKEN, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import llm
import probatio
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.tchin.const import DOMAIN, LLM_API_ID, LLM_TOOL_NAME, SERVICE_GET_INVENTORY

from .conftest import API_URL, INVENTORY, setup_entry


def _llm_context() -> llm.LLMContext:
    return llm.LLMContext(platform="test", context=Context(), language="fr", assistant="conversation", device_id=None)


@pytest.mark.parametrize(
    ("status", "state"),
    [
        (401, ConfigEntryState.SETUP_ERROR),
        (404, ConfigEntryState.SETUP_RETRY),
        (429, ConfigEntryState.SETUP_RETRY),
        (500, ConfigEntryState.SETUP_RETRY),
    ],
)
async def test_setup_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    status: int,
    state: ConfigEntryState,
) -> None:
    """A refused token starts reauth; other errors retry later."""
    aioclient_mock.get(API_URL, status=status)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is state
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == SOURCE_REAUTH for f in flows) is (status == 401)


async def test_sensors(hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry) -> None:
    """Every sensor reads the summary or counts flags."""
    await setup_entry(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    expected = {
        "sensor.tchin_bottles": "3",
        "sensor.tchin_products_in_stock": "2",
        "sensor.tchin_bar_value": "73.38",
        "sensor.tchin_amount_paid": "106.0",
        "sensor.tchin_to_buy": "2",
        "sensor.tchin_to_taste": "1",
    }
    for entity_id, value in expected.items():
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.state == value, entity_id
    assert hass.states.get("sensor.tchin_to_buy").attributes["bottles"] == ["Vermouth rouge", "Rhum fini"]
    assert hass.states.get("sensor.tchin_bar_value").attributes["unit_of_measurement"] == "CAD"
    assert "bottles" not in hass.states.get("sensor.tchin_bottles").attributes


async def test_sensors_unavailable_then_back(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Sensors go unavailable when Tchin stops answering and come back."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    await setup_entry(hass, config_entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, status=500)
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tchin_bottles").state == STATE_UNAVAILABLE

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, json=INVENTORY)
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tchin_bottles").state == "3"


async def test_unload(hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry) -> None:
    """Unloading removes the Assist API."""
    await setup_entry(hass, config_entry)
    assert any(api.id == LLM_API_ID for api in llm.async_get_apis(hass))
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert not any(api.id == LLM_API_ID for api in llm.async_get_apis(hass))


async def test_llm_tool(hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry) -> None:
    """The Assist API exposes one read-only tool that searches fresh data."""
    await setup_entry(hass, config_entry)
    instance = await llm.async_get_api(hass, LLM_API_ID, _llm_context())
    assert "Tchin" in instance.api_prompt
    assert [tool.name for tool in instance.tools] == [LLM_TOOL_NAME]
    tool = instance.tools[0]
    assert tool.annotations.read_only is True
    assert tool.integration == DOMAIN
    # Conversation agents (Gemini, OpenAI...) turn the parameters into an OpenAPI schema
    schema = probatio.to_openapi(tool.parameters)
    assert set(schema["properties"]) == {"query", "in_stock_only", "to_buy_only", "to_taste_only"}
    assert schema["properties"]["query"]["type"] == "string"

    calls = mock_api.call_count
    result = await instance.tools[0].async_call(
        hass, llm.ToolInput(tool_name=LLM_TOOL_NAME, tool_args={"query": "gin"}), _llm_context()
    )
    assert mock_api.call_count == calls + 1
    assert result.error is False
    assert [b["name"] for b in result.data["bottles"]] == ["Gin Ungava"]
    assert result.data["summary"]["units"] == 3

    result = await instance.tools[0].async_call(
        hass,
        llm.ToolInput(tool_name=LLM_TOOL_NAME, tool_args={"in_stock_only": False, "to_buy_only": True}),
        _llm_context(),
    )
    assert [b["name"] for b in result.data["bottles"]] == ["Vermouth rouge", "Rhum fini"]

    result = await instance.tools[0].async_call(
        hass, llm.ToolInput(tool_name=LLM_TOOL_NAME, tool_args={"to_taste_only": True}), _llm_context()
    )
    assert [b["name"] for b in result.data["bottles"]] == ["Vermouth rouge"]


async def test_llm_tool_stale(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """When Tchin stops answering, the last inventory is used and marked as stale."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    await setup_entry(hass, config_entry)
    instance = await llm.async_get_api(hass, LLM_API_ID, _llm_context())
    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, status=500)
    result = await instance.tools[0].async_call(
        hass, llm.ToolInput(tool_name=LLM_TOOL_NAME, tool_args={}), _llm_context()
    )
    assert result.data["stale"] is True
    assert len(result.data["bottles"]) == 2


async def test_llm_tool_no_data(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """Without any inventory, the tool answers with an error."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    await setup_entry(hass, config_entry)
    instance = await llm.async_get_api(hass, LLM_API_ID, _llm_context())
    config_entry.runtime_data.data = None
    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, status=500)
    result = await instance.tools[0].async_call(
        hass, llm.ToolInput(tool_name=LLM_TOOL_NAME, tool_args={}), _llm_context()
    )
    assert result.error is True
    assert "error" in result.data


async def test_get_inventory_action(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """The action returns the same search as the tool."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    await setup_entry(hass, config_entry)
    response = await hass.services.async_call(
        DOMAIN, SERVICE_GET_INVENTORY, {"query": "vermouth"}, blocking=True, return_response=True
    )
    assert [b["name"] for b in response["bottles"]] == ["Vermouth rouge"]
    assert "stale" not in response

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, status=500)
    response = await hass.services.async_call(
        DOMAIN, SERVICE_GET_INVENTORY, {"in_stock_only": False}, blocking=True, return_response=True
    )
    assert response["stale"] is True
    assert response["matches"] == 3

    config_entry.runtime_data.data = None
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(DOMAIN, SERVICE_GET_INVENTORY, {}, blocking=True, return_response=True)


async def test_get_inventory_action_not_loaded(
    hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """The action refuses to run without a loaded entry."""
    await setup_entry(hass, config_entry)
    await hass.config_entries.async_unload(config_entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, SERVICE_GET_INVENTORY, {}, blocking=True, return_response=True)


async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    mock_api: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Diagnostics redact the token and leave out bottle details."""
    await setup_entry(hass, config_entry)
    diag = await get_diagnostics_for_config_entry(hass, hass_client, config_entry)
    assert diag["entry"][CONF_API_TOKEN] == "**REDACTED**"
    assert diag["bottle_count"] == 3
    assert diag["summary"] == INVENTORY["summary"]
    assert "Gin Ungava" not in str(diag)
