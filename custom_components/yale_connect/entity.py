"""Base entity and device info for Yale Connect."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import YaleDevice
from .const import DOMAIN, MANUFACTURER
from .coordinator import YaleConnectCoordinator


def build_device_info(dev: YaleDevice, via_device_id: str | None = None) -> DeviceInfo:
    """Device registry info for a Yale device (hub or lock)."""
    kwargs: dict[str, Any] = {}
    if via_device_id is not None:
        kwargs["via_device_id"] = via_device_id
    return DeviceInfo(
        identifiers={(DOMAIN, str(dev.device_id))},
        name=dev.name,
        manufacturer=MANUFACTURER,
        model=f"{dev.category} (model {dev.model_id})",
        sw_version=dev.firmware,
        suggested_area=dev.home_name or None,
        **kwargs,
    )


@callback
def async_register_gateways(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: YaleConnectCoordinator
) -> None:
    """Register hubs before their child devices so children can reference them.

    `via_device_id` needs the parent's device-registry id, which only exists once
    the parent is registered.
    """
    registry = dr.async_get(hass)
    for dev in coordinator.data.devices.values():
        if dev.is_gateway:
            device = registry.async_get_or_create_from_info(
                config_entry_id=entry.entry_id, device_info=build_device_info(dev)
            )
            coordinator.via_device_ids[dev.device_id] = device.id


class YaleConnectEntity(CoordinatorEntity[YaleConnectCoordinator]):
    """Entity bound to one Yale Connect device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: YaleConnectCoordinator, device_id: int, key: str) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_{key}"
        dev = self.device
        via = coordinator.via_device_ids.get(dev.parent_id) if dev.parent_id else None
        self._attr_device_info = build_device_info(dev, via)

    @property
    def device(self) -> YaleDevice:
        return self.coordinator.data.devices[self._device_id]

    @property
    def available(self) -> bool:
        return super().available and self._device_id in self.coordinator.data.devices
