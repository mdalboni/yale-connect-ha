"""Read-only binary sensors: lock state, low battery, connectivity."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import YaleDevice
from .coordinator import YaleConnectConfigEntry, YaleConnectCoordinator
from .entity import YaleConnectEntity


@dataclass(frozen=True, kw_only=True)
class YaleBinaryDescription(BinarySensorEntityDescription):
    value_fn: Callable[[YaleDevice], bool | None]
    supported_fn: Callable[[YaleDevice], bool]


DESCRIPTIONS: tuple[YaleBinaryDescription, ...] = (
    # HA's LOCK device class: on = unlocked, off = locked.
    YaleBinaryDescription(
        key="lock",
        translation_key="lock",
        device_class=BinarySensorDeviceClass.LOCK,
        value_fn=lambda d: None if d.is_locked is None else not d.is_locked,
        supported_fn=lambda d: d.is_lock,
    ),
    YaleBinaryDescription(
        key="low_battery",
        device_class=BinarySensorDeviceClass.BATTERY,
        value_fn=lambda d: d.low_battery,
        supported_fn=lambda d: d.is_lock and d.low_battery is not None,
    ),
    YaleBinaryDescription(
        key="online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.online,
        supported_fn=lambda d: d.online is not None,
    ),
    YaleBinaryDescription(
        key="firmware_update",
        device_class=BinarySensorDeviceClass.UPDATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.new_firmware_available,
        supported_fn=lambda d: d.new_firmware_available is not None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: YaleConnectConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        YaleBinarySensor(coordinator, dev.device_id, desc)
        for dev in coordinator.data.devices.values()
        for desc in DESCRIPTIONS
        if desc.supported_fn(dev)
    )


class YaleBinarySensor(YaleConnectEntity, BinarySensorEntity):
    entity_description: YaleBinaryDescription

    def __init__(
        self,
        coordinator: YaleConnectCoordinator,
        device_id: int,
        description: YaleBinaryDescription,
    ) -> None:
        super().__init__(coordinator, device_id, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.device)

    @property
    def extra_state_attributes(self) -> dict[str, str | None] | None:
        if self.entity_description.key == "lock":
            return {"raw_state": self.device.raw_state}
        return None
