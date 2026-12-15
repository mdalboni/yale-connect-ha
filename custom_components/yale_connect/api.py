"""Read-only client for the Yale Connect (Latin America) cloud API.

This module has no Home Assistant imports so it can be used standalone
(see scripts/probe.py).

SAFETY: this client is intentionally read-only. It never calls lock/unlock
endpoints, and `sync()` refuses to send an account that carries any pending
create/update/delete marker, so a refresh can never write data.
The only endpoints used are listed in READ_ONLY_ENDPOINTS.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
import logging
import re
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

API_BASE = "https://api.connectservices.assaabloy.com/api/YaleConnect/"
# Public constants baked into the Yale Connect app (brandToken.platformToken).
BRAND_PLATFORM_GUID = "A46A26A6-2AE7-11ED-A261-0242AC120002.3939e0f2-08e5-4bb1-b3a6-ddb1183666d3"
STATUS_OK = "200"

# Values the app puts in "*US" fields to ask the server to write something.
# Anything else in those fields is a server-issued version stamp.
WRITE_MARKERS = {"-2", "-1", "0", "1"}

CATEGORY_GATEWAY = "Gateway"
CATEGORY_LOCK = "Lock"

LOCK_STATE_LOCKED = "1"
LOCK_STATE_UNLOCKED = "2"

ACCESS_STATUS_LOCKED = 1
ACCESS_STATUS_UNLOCKED = 2

EP_LOGIN = "Account/Login"
EP_SYNC = "App/SyncAccount"
EP_ACCESS_REGISTERS = "AccessControl/GetAccessRegistersForHome"
EP_NOTIFICATIONS = "Notification/EnumNotifications"
READ_ONLY_ENDPOINTS = frozenset({EP_LOGIN, EP_SYNC, EP_ACCESS_REGISTERS, EP_NOTIFICATIONS})

TIMEOUT = aiohttp.ClientTimeout(total=30)


class YaleConnectError(Exception):
    """Generic API error."""


class YaleConnectAuthError(YaleConnectError):
    """Credentials or token rejected."""


@dataclass(frozen=True)
class YaleDevice:
    """A device as reported by SyncAccount."""

    device_id: int
    home_id: int
    home_name: str
    name: str
    category: str
    controller_type: str | None
    model_id: int | None
    online: bool | None
    raw_state: str | None
    low_battery: bool | None
    battery_level: int | None
    firmware: str | None
    parent_id: int | None
    new_firmware_available: bool | None

    @property
    def is_gateway(self) -> bool:
        return self.category == CATEGORY_GATEWAY

    @property
    def is_lock(self) -> bool:
        return self.category == CATEGORY_LOCK or (self.controller_type or "").lower() == "lock"

    @property
    def is_locked(self) -> bool | None:
        """True/False when known, None when the hub reports unknown (0/255)."""
        if self.raw_state == LOCK_STATE_LOCKED:
            return True
        if self.raw_state == LOCK_STATE_UNLOCKED:
            return False
        return None


type RecordKey = tuple[int, str, int | None, str, str]


@dataclass(frozen=True)
class YaleHome:
    home_id: int
    name: str
    role_id: int | None
    tz: tzinfo | None


@dataclass(frozen=True)
class AccessRecord:
    """One entry of the usage log ("Registros de Uso")."""

    device_id: int
    device_name: str
    category: str
    time: datetime  # timezone-aware
    status_id: int | None
    status: str
    source: str
    reason: str
    user: str
    platform: str

    @property
    def key(self) -> RecordKey:
        return (self.device_id, self.time.isoformat(), self.status_id, self.source, self.user)

    @property
    def is_locked(self) -> bool | None:
        if self.status_id == ACCESS_STATUS_LOCKED:
            return True
        if self.status_id == ACCESS_STATUS_UNLOCKED:
            return False
        return None


@dataclass(frozen=True)
class Alert:
    """An app notification (e.g. door forced while locked)."""

    notification_id: int
    device_id: int | None
    title: str
    body: str
    reason_id: int | None
    time: datetime  # UTC
    unread: bool | None


_UTC_RE = re.compile(r"UTC\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?")


def parse_home_tz(description: str | None) -> tzinfo | None:
    """'BRA: UTC-3 Sao Paulo' -> UTC-03:00. timeZoneOffset is unreliable (0)."""
    match = _UTC_RE.search(description or "")
    if not match:
        return None
    sign = -1 if match.group(1) == "-" else 1
    delta = timedelta(hours=int(match.group(2)), minutes=int(match.group(3) or 0))
    return timezone(sign * delta)


def parse_homes(account: dict[str, Any]) -> list[YaleHome]:
    return [
        YaleHome(
            home_id=int(h["homeId"]),
            name=h.get("description") or "",
            role_id=_as_int(h.get("roleId")),
            tz=parse_home_tz(h.get("timeZoneDescription")),
        )
        for h in account.get("homeList") or []
        if h.get("homeId") is not None
    ]


def _parse_dt(value: str, tz: tzinfo) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=tz)


def parse_access_records(items: Any, tz: tzinfo) -> list[AccessRecord]:
    records: list[AccessRecord] = []
    for item in items if isinstance(items, list) else []:
        try:
            records.append(
                AccessRecord(
                    device_id=int(item["deviceId"]),
                    device_name=item.get("deviceDescription") or "",
                    category=item.get("category") or "",
                    time=_parse_dt(item["operationDateTime"], tz),
                    status_id=_as_int(item.get("statusId")),
                    status=item.get("statusName") or "",
                    source=item.get("sourceName") or "",
                    reason=item.get("reasonName") or "",
                    user=item.get("userName") or "",
                    platform=item.get("platformName") or "",
                )
            )
        except (KeyError, TypeError, ValueError):
            _LOGGER.debug("Skipping unparsable access record: %s", item)
    records.sort(key=lambda r: r.time)
    return records


def parse_alerts(items: Any) -> list[Alert]:
    alerts: list[Alert] = []
    for item in items if isinstance(items, list) else []:
        try:
            alerts.append(
                Alert(
                    notification_id=int(item["notificationID"]),
                    device_id=_as_int(item.get("deviceID")),
                    title=item.get("title") or "",
                    body=item.get("body") or "",
                    reason_id=_as_int(item.get("notificationReasonID")),
                    time=_parse_dt(item["createdOnUTC"], UTC),
                    unread=item.get("unread"),
                )
            )
        except (KeyError, TypeError, ValueError):
            _LOGGER.debug("Skipping unparsable notification: %s", item)
    alerts.sort(key=lambda a: a.time)
    return alerts


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_devices(account: dict[str, Any]) -> list[YaleDevice]:
    """Flatten homeList[].deviceList[] into YaleDevice objects."""
    devices: list[YaleDevice] = []
    for home in account.get("homeList") or []:
        for dev in home.get("deviceList") or []:
            params = dev.get("deviceParameters") or {}
            state = params.get("state")
            low_battery = params.get("lowBattery")
            devices.append(
                YaleDevice(
                    device_id=int(dev["deviceId"]),
                    home_id=int(home.get("homeId") or 0),
                    home_name=home.get("description") or "",
                    name=dev.get("description")
                    or params.get("reportedName")
                    or f"Yale {dev['deviceId']}",
                    category=dev.get("category") or "",
                    controller_type=dev.get("controllerType"),
                    model_id=_as_int(dev.get("deviceModelId")),
                    online=dev.get("isOnline"),
                    raw_state=None if state is None else str(state),
                    low_battery=None if low_battery is None else bool(low_battery),
                    battery_level=_as_int(params.get("batteryLevel")),
                    firmware=(params.get("firmwareVersion") or "").strip() or None,
                    parent_id=_as_int(params.get("parentDeviceId")),
                    new_firmware_available=dev.get("newFirmwareAvailable"),
                )
            )
    return devices


def find_write_markers(obj: Any, path: str = "") -> list[str]:
    """Return paths of "*US" fields holding a write marker."""
    hits: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            sub = f"{path}.{key}"
            if key.endswith("US") and str(value) in WRITE_MARKERS:
                hits.append(sub)
            hits.extend(find_write_markers(value, sub))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            hits.extend(find_write_markers(value, f"{path}[{i}]"))
    return hits


class YaleConnectClient:
    """Async, read-only client."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
        installation_id: str,
        *,
        token: str | None = None,
        client_name: str = "Home Assistant",
    ) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._installation_id = installation_id
        self._client_name = client_name
        self.token = token
        self.account: dict[str, Any] | None = None

    def _headers(self) -> dict[str, str]:
        headers = {
            "brandPlatformGUID": BRAND_PLATFORM_GUID,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.token:
            headers["access-token"] = self.token
        return headers

    async def _post(self, path: str, body: Any) -> Any:
        if path not in READ_ONLY_ENDPOINTS:
            raise YaleConnectError(f"Refusing to call non-allowlisted endpoint {path}")
        try:
            async with self._session.post(
                API_BASE + path, json=body, headers=self._headers(), timeout=TIMEOUT
            ) as resp:
                if resp.status in (401, 403):
                    raise YaleConnectAuthError(f"{path}: HTTP {resp.status}")
                if resp.status >= 400:
                    text = await resp.text()
                    raise YaleConnectError(f"{path}: HTTP {resp.status}: {text[:200]}")
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise YaleConnectError(f"{path}: {err}") from err

    async def login(self) -> dict[str, Any]:
        """Log in and return the account. Stores the session token."""
        body = {
            "email": self._email,
            "password": self._password,
            "mobileInformation": {
                "os": "Home Assistant",
                "information": self._client_name,
                "appVersion": "browser",
                "pushToken": "",
                "UUID": self._installation_id,
            },
        }
        self.token = None
        data = await self._post(EP_LOGIN, body)
        token = (data or {}).get("accessToken")
        account = (data or {}).get("accountData")
        if not token or not isinstance(account, dict):
            keys = sorted(data.keys()) if isinstance(data, dict) else type(data).__name__
            raise YaleConnectAuthError(f"Login rejected (response keys: {keys})")
        self.token = token
        self.account = account
        return account

    async def sync(self) -> dict[str, Any]:
        """Refresh the account via App/SyncAccount without writing anything."""
        if not self.token or self.account is None:
            return await self.login()

        markers = find_write_markers(self.account)
        if markers:
            # Never send a pending change. Re-login gives a clean server copy.
            _LOGGER.warning("Pending write markers found, re-logging in: %s", markers)
            return await self.login()

        try:
            data = await self._post(EP_SYNC, self.account)
        except YaleConnectAuthError:
            return await self.login()

        status = str(((data or {}).get("status") or {}).get("code"))
        account = (data or {}).get("account")
        if status != STATUS_OK or not isinstance(account, dict):
            # Possibly an expired token reported in-band; login returns a fresh account.
            _LOGGER.debug("SyncAccount status %s, falling back to login", status)
            return await self.login()
        self.account = account
        return account

    async def get_devices(self) -> list[YaleDevice]:
        return parse_devices(await self.sync())

    async def _authed_post(self, path: str, body: Any) -> Any:
        """POST with the session token, logging in again once if it was rejected."""
        if not self.token:
            await self.login()
        try:
            return await self._post(path, body)
        except YaleConnectAuthError:
            await self.login()
            return await self._post(path, body)

    async def get_access_records(self, home_id: int, day: date, tz: tzinfo) -> list[AccessRecord]:
        """Usage log of one home for one (home-local) day, oldest first."""
        body = {"homeId": home_id, "date": {"year": day.year, "month": day.month, "day": day.day}}
        return parse_access_records(await self._authed_post(EP_ACCESS_REGISTERS, body), tz)

    async def get_alerts(self) -> list[Alert]:
        """Account notifications (does not mark them as read), oldest first."""
        return parse_alerts(await self._authed_post(EP_NOTIFICATIONS, {}))
