"""Shared fixtures."""

from collections.abc import Generator
from typing import Any

from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tchin.const import DOMAIN

URL = "https://tchin.example.com"
API_URL = f"{URL}/api/inventory"
TOKEN = "0123456789abcdef0123456789abcdef"

INVENTORY: dict[str, Any] = {
    "app": "Tchin 1.20.0",
    "generated_at": "2026-12-10T20:00:00-05:00",
    "currency": "CAD",
    "summary": {"bottles": 3, "in_stock": 2, "units": 3, "value_saq": 73.38, "value_paid": 106.0, "to_buy": 1},
    "bottles": [
        {
            "id": 2,
            "name": "Vermouth rouge",
            "category": "Apéritif",
            "family": "Vermouth",
            "taste_tag": "Fruité et généreux",
            "alcohol": "16 %",
            "qty": 1,
            "restock_at": 1,
            "to_buy": True,
            "opened_level_pct": 25,
            "to_taste": True,
            "saq_price": 22.0,
        },
        {
            "id": 1,
            "name": "Gin Ungava",
            "category": "Spiritueux",
            "family": "Gin",
            "taste_tag": "Aromatique et rond",
            "alcohol": "43,1 %",
            "country": "Canada",
            "qty": 2,
            "to_buy": False,
            "to_taste": False,
            "price_paid": 42.0,
            "saq_price": 45.25,
            "notes": "Super en tonic",
        },
        {
            "id": 3,
            "name": "Rhum fini",
            "category": "Spiritueux",
            "family": "Rhum",
            "qty": 0,
            "to_buy": True,
            "to_taste": False,
        },
    ],
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> Generator[None]:
    """Load the integration from custom_components."""
    return


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A configured Tchin entry."""
    return MockConfigEntry(domain=DOMAIN, title="Tchin", unique_id=URL, data={CONF_URL: URL, CONF_API_TOKEN: TOKEN})


@pytest.fixture
def mock_api(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """The Tchin API answering with INVENTORY."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    return aioclient_mock


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add and set up the entry."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
