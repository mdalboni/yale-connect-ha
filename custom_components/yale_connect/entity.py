"""Base entity for Yale Connect."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import YaleDevice
from .const import DOMAIN, MANUFACTURER
from .coordinator import YaleConnectCoordinator


class YaleConnectEntity(CoordinatorEntity[YaleConnectCoordinator]):
    """Entity bound to one Yale Connect device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: YaleConnectCoordinator, device_id: int, key: str) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_{key}"
        dev = self.device
        info = DeviceInfo(
            identifiers={(DOMAIN, str(device_id))},
            name=dev.name,
            manufacturer=MANUFACTURER,
            model=f"{dev.category} (model {dev.model_id})",
            sw_version=dev.firmware,
            suggested_area=dev.home_name or None,
        )
        if dev.parent_id and dev.parent_id in coordinator.data.devices:
            info["via_device"] = (DOMAIN, str(dev.parent_id))
        self._attr_device_info = info

    @property
    def device(self) -> YaleDevice:
        return self.coordinator.data.devices[self._device_id]

    @property
    def available(self) -> bool:
        return super().available and self._device_id in self.coordinator.data.devices
