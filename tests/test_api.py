"""Tests for the API client."""

import json
from pathlib import Path

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tchin.api import (
    TchinApiDisabledError,
    TchinAuthError,
    TchinClient,
    TchinConnectionError,
    TchinRateLimitError,
    normalize_url,
)
from custom_components.tchin.const import VERSION

from .conftest import API_URL, INVENTORY, TOKEN, URL


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://tchin.example.com", URL),
        ("https://tchin.example.com/", URL),
        ("tchin.example.com", URL),
        ("  https://tchin.example.com/?x=1#top ", URL),
        ("http://192.168.1.5:8080/", "http://192.168.1.5:8080"),
        ("https://example.com/tchin/", "https://example.com/tchin"),
    ],
)
def test_normalize_url(raw: str, expected: str) -> None:
    """URLs are cleaned up."""
    assert normalize_url(raw) == expected


@pytest.mark.parametrize("raw", ["ftp://tchin.example.com", "https://", "http:///x"])
def test_normalize_url_invalid(raw: str) -> None:
    """Bad URLs are refused."""
    with pytest.raises(ValueError):
        normalize_url(raw)


async def test_get_inventory_sends_token(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """The token goes in the Authorization header."""
    aioclient_mock.get(API_URL, json=INVENTORY)
    client = TchinClient(async_get_clientsession(hass), URL + "/", TOKEN)
    assert await client.async_get_inventory() == INVENTORY
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == f"Bearer {TOKEN}"
    assert "python" not in aioclient_mock.mock_calls[0][3]["User-Agent"].lower()


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"status": 401}, TchinAuthError),
        ({"status": 404}, TchinApiDisabledError),
        ({"status": 429}, TchinRateLimitError),
        ({"status": 500}, TchinConnectionError),
        ({"status": 302}, TchinConnectionError),
        ({"json": {"error": "x"}}, TchinConnectionError),
        ({"json": ["x"]}, TchinConnectionError),
        ({"text": "<html>"}, TchinConnectionError),
        ({"exc": aiohttp.ClientError()}, TchinConnectionError),
        ({"exc": TimeoutError()}, TchinConnectionError),
    ],
)
async def test_get_inventory_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs: dict, error: type[Exception]
) -> None:
    """Each failure maps to its error."""
    aioclient_mock.get(API_URL, **kwargs)
    client = TchinClient(async_get_clientsession(hass), URL, TOKEN)
    with pytest.raises(error):
        await client.async_get_inventory()


def test_user_agent_version_matches_manifest() -> None:
    """The user agent carries the manifest version."""
    manifest = json.loads((Path(__file__).parent.parent / "custom_components/tchin/manifest.json").read_text())
    assert manifest["version"] == VERSION
