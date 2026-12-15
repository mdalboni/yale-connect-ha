"""Read-only sensors: battery level, last activity (usage log) and last alert."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import YaleConnectConfigEntry, YaleConnectCoordinator
from .entity import YaleConnectEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: YaleConnectConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = []
    for dev in coordinator.data.devices.values():
        if dev.battery_level is not None:
            entities.append(YaleBatterySensor(coordinator, dev.device_id))
        if dev.is_lock:
            entities.append(YaleLastActivitySensor(coordinator, dev.device_id))
            entities.append(YaleLastAlertSensor(coordinator, dev.device_id))
    async_add_entities(entities)


class YaleBatterySensor(YaleConnectEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: YaleConnectCoordinator, device_id: int) -> None:
        super().__init__(coordinator, device_id, "battery")

    @property
    def native_value(self) -> int | None:
        return self.device.battery_level


class YaleLastActivitySensor(YaleConnectEntity, SensorEntity):
    """Time of the latest usage-log entry; details in attributes."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "last_activity"

    def __init__(self, coordinator: YaleConnectCoordinator, device_id: int) -> None:
        super().__init__(coordinator, device_id, "last_activity")

    @property
    def native_value(self) -> datetime | None:
        rec = self.coordinator.data.last_activity.get(self._device_id)
        return rec.time if rec else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        rec = self.coordinator.data.last_activity.get(self._device_id)
        if rec is None:
            return None
        return {
            "locked": rec.is_locked,
            "status": rec.status,
            "source": rec.source,
            "reason": rec.reason,
            "user": rec.user,
        }


class YaleLastAlertSensor(YaleConnectEntity, SensorEntity):
    """Time of the latest app alert for this device (e.g. door forced)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "last_alert"

    def __init__(self, coordinator: YaleConnectCoordinator, device_id: int) -> None:
        super().__init__(coordinator, device_id, "last_alert")

    @property
    def native_value(self) -> datetime | None:
        alert = self.coordinator.data.last_alert.get(self._device_id)
        return alert.time if alert else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        alert = self.coordinator.data.last_alert.get(self._device_id)
        if alert is None:
            return None
        return {"title": alert.title, "message": alert.body, "reason_id": alert.reason_id}
