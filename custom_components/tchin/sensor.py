"""Sensors: what the bar holds, its value and what to buy."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TchinConfigEntry, TchinCoordinator

PARALLEL_UPDATES = 0


def _names(data: dict[str, Any], flag: str) -> list[str]:
    return [b["name"] for b in data["bottles"] if b.get(flag)]


@dataclass(frozen=True, kw_only=True)
class TchinSensorDescription(SensorEntityDescription):
    """A sensor read from the inventory."""

    value_fn: Callable[[dict[str, Any]], float | int | None]
    names_flag: str | None = None


SENSORS: tuple[TchinSensorDescription, ...] = (
    TchinSensorDescription(
        key="bottles",
        translation_key="bottles",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d["summary"].get("units"),
    ),
    TchinSensorDescription(
        key="products_in_stock",
        translation_key="products_in_stock",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d["summary"].get("in_stock"),
    ),
    TchinSensorDescription(
        key="value",
        translation_key="value",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="CAD",
        suggested_display_precision=2,
        value_fn=lambda d: d["summary"].get("value_saq"),
    ),
    TchinSensorDescription(
        key="value_paid",
        translation_key="value_paid",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="CAD",
        suggested_display_precision=2,
        value_fn=lambda d: d["summary"].get("value_paid"),
    ),
    TchinSensorDescription(
        key="to_buy",
        translation_key="to_buy",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: len(_names(d, "to_buy")),
        names_flag="to_buy",
    ),
    TchinSensorDescription(
        key="to_taste",
        translation_key="to_taste",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: len(_names(d, "to_taste")),
        names_flag="to_taste",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: TchinConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensors."""
    async_add_entities(TchinSensor(entry.runtime_data, description) for description in SENSORS)


class TchinSensor(CoordinatorEntity[TchinCoordinator], SensorEntity):
    """One inventory figure."""

    entity_description: TchinSensorDescription
    _attr_has_entity_name = True
    # The list of bottle names changes often and is only useful now: keep it out of the history.
    _unrecorded_attributes = frozenset({"bottles"})

    def __init__(self, coordinator: TchinCoordinator, description: TchinSensorDescription) -> None:
        """Attach the sensor to the Tchin service device."""
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Tchin",
            manufacturer="Tchin",
            model="Bar inventory",
            sw_version=str(coordinator.data.get("app", "")).removeprefix("Tchin ") or None,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=entry.data[CONF_URL],
        )

    @property
    def native_value(self) -> float | int | None:
        """The figure."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Names of the bottles counted by this sensor."""
        if flag := self.entity_description.names_flag:
            return {"bottles": _names(self.coordinator.data, flag)}
        return None
