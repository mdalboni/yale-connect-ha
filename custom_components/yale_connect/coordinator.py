"""Polling coordinator for Yale Connect (read-only)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    AccessRecord,
    Alert,
    RecordKey,
    YaleConnectAuthError,
    YaleConnectClient,
    YaleConnectError,
    YaleDevice,
    YaleHome,
    parse_homes,
)
from .const import DOMAIN, EVENT_ACTIVITY, EVENT_ALERT, ROLE_ADMIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type YaleConnectConfigEntry = ConfigEntry[YaleConnectCoordinator]


@dataclass
class YaleConnectData:
    devices: dict[int, YaleDevice] = field(default_factory=dict)
    last_activity: dict[int, AccessRecord] = field(default_factory=dict)
    last_alert: dict[int, Alert] = field(default_factory=dict)


class YaleConnectCoordinator(DataUpdateCoordinator[YaleConnectData]):
    """Fetch devices (SyncAccount), usage log and alerts; fire events for new ones."""

    config_entry: YaleConnectConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: YaleConnectConfigEntry, client: YaleConnectClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self._seen_records: set[RecordKey] = set()
        self._seen_alerts: set[int] = set()
        self._last_day: dict[int, date] = {}
        self._first_run = True
        # Yale device id -> device-registry id, filled for hubs at setup.
        self.via_device_ids: dict[int, str] = {}

    async def _async_update_data(self) -> YaleConnectData:
        try:
            devices = {d.device_id: d for d in await self.client.get_devices()}
        except YaleConnectAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except YaleConnectError as err:
            raise UpdateFailed(str(err)) from err

        # History is best-effort: a failure here must not make the devices unavailable.
        homes = parse_homes(self.client.account or {})
        records: list[AccessRecord] = []
        alerts: list[Alert] = []
        try:
            records = await self._fetch_records(homes, devices)
        except YaleConnectError as err:
            _LOGGER.warning("Could not fetch the usage log: %s", err)
        try:
            alerts = await self.client.get_alerts()
        except YaleConnectError as err:
            _LOGGER.warning("Could not fetch notifications: %s", err)

        data = YaleConnectData(devices=devices)
        if self.data:  # keep last known history across days
            data.last_activity.update(self.data.last_activity)
            data.last_alert.update(self.data.last_alert)

        for rec in records:
            data.last_activity[rec.device_id] = rec
            if rec.key not in self._seen_records:
                self._seen_records.add(rec.key)
                if not self._first_run:
                    self._fire_activity(rec)

        for alert in alerts:
            if alert.device_id is not None:
                data.last_alert[alert.device_id] = alert
            if alert.notification_id not in self._seen_alerts:
                self._seen_alerts.add(alert.notification_id)
                if not self._first_run:
                    self._fire_alert(alert)

        self._first_run = False
        return data

    async def _fetch_records(
        self, homes: list[YaleHome], devices: dict[int, YaleDevice]
    ) -> list[AccessRecord]:
        """Today's usage log per home (plus yesterday right after midnight)."""
        records: list[AccessRecord] = []
        for home in homes:
            if home.role_id != ROLE_ADMIN:
                continue  # the app only shows the usage log to home owners
            if not any(d.home_id == home.home_id and d.is_lock for d in devices.values()):
                continue
            tz = home.tz or dt_util.get_default_time_zone()
            today = datetime.now(tz).date()
            days = [today]
            last = self._last_day.get(home.home_id)
            if last is not None and last != today:
                days.insert(0, today - timedelta(days=1))
            self._last_day[home.home_id] = today
            for day in days:
                records.extend(await self.client.get_access_records(home.home_id, day, tz))
        records.sort(key=lambda r: r.time)
        return records

    def _fire_activity(self, rec: AccessRecord) -> None:
        self.hass.bus.async_fire(
            EVENT_ACTIVITY,
            {
                "yale_device_id": rec.device_id,
                "device_name": rec.device_name,
                "time": rec.time.isoformat(),
                "locked": rec.is_locked,
                "status": rec.status,
                "source": rec.source,
                "reason": rec.reason,
                "user": rec.user,
            },
        )

    def _fire_alert(self, alert: Alert) -> None:
        self.hass.bus.async_fire(
            EVENT_ALERT,
            {
                "yale_device_id": alert.device_id,
                "title": alert.title,
                "message": alert.body,
                "reason_id": alert.reason_id,
                "time": alert.time.isoformat(),
            },
        )
