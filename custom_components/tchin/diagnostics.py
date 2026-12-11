"""Diagnostics, with the token redacted. Bottle details are left out: only the summary is included."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant

from .coordinator import TchinConfigEntry

TO_REDACT = {CONF_API_TOKEN}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TchinConfigEntry) -> dict[str, Any]:
    """Return the configuration, the last update status and the inventory summary."""
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "app": data.get("app"),
        "generated_at": data.get("generated_at"),
        "summary": data.get("summary"),
        "bottle_count": len(data.get("bottles", [])),
        "fields_seen": sorted({key for bottle in data.get("bottles", []) for key in bottle}),
    }
