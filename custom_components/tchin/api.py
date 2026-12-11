"""Client for the read-only inventory API of a Tchin server."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
from yarl import URL

from .const import API_PATH, REQUEST_TIMEOUT, USER_AGENT


class TchinError(Exception):
    """Base error of the Tchin client."""


class TchinConnectionError(TchinError):
    """The server cannot be reached or answered something unexpected."""


class TchinAuthError(TchinError):
    """The API token was refused."""


class TchinApiDisabledError(TchinError):
    """The server answers 404: API_TOKEN is not set or the server is too old."""


class TchinRateLimitError(TchinError):
    """The server answers 429: too many wrong tokens from this address, or the hourly limit."""


def normalize_url(url: str) -> str:
    """Return the base URL without a trailing slash, query or fragment, with a scheme."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    parsed = URL(url)
    if parsed.scheme not in ("http", "https") or not parsed.host:
        raise ValueError(url)
    return str(parsed.with_query(None).with_fragment(None)).rstrip("/")


class TchinClient:
    """Read the inventory of one Tchin server."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        """Keep the shared session, the base URL and the token."""
        self._session = session
        self._url = normalize_url(url) + API_PATH
        self._token = token

    async def async_get_inventory(self) -> dict[str, Any]:
        """Return the whole inventory: summary and every bottle, finished ones included."""
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                response = await self._session.get(
                    self._url,
                    headers={
                        "Authorization": f"Bearer {self._token}",
                        "Accept": "application/json",
                        # Firewalls in front of Tchin often block "python" user agents.
                        "User-Agent": USER_AGENT,
                    },
                    allow_redirects=False,
                )
                status = response.status
                data = await response.json(content_type=None) if status == 200 else None
        except (TimeoutError, aiohttp.ClientError, ValueError) as err:
            raise TchinConnectionError(str(err) or type(err).__name__) from err

        if status == 401:
            raise TchinAuthError
        if status == 404:
            raise TchinApiDisabledError
        if status == 429:
            raise TchinRateLimitError
        if status != 200:
            raise TchinConnectionError(f"HTTP {status}")
        if not isinstance(data, dict) or not isinstance(data.get("bottles"), list):
            raise TchinConnectionError("unexpected answer")
        return data
