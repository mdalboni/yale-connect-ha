"""Offline tests for the read-only API client (see README for the command)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from custom_components.yale_connect import api

ROOT = Path(__file__).resolve().parent.parent

ACCOUNT = {
    "accountUS": "fe92ab6d-c54d-4451-b3af-fda7c11148b5",
    "homeList": [
        {"homeId": 1, "description": "Empty", "homeUS": "abc", "deviceList": []},
        {
            "homeId": 2,
            "description": "House",
            "homeUS": "def",
            "deviceList": [
                {
                    "deviceId": 10,
                    "description": "Hub",
                    "category": "Gateway",
                    "controllerType": "Hub",
                    "deviceModelId": 3,
                    "isOnline": True,
                    "deviceUS": "x1",
                    "deviceParameters": {"firmwareVersion": "1.2.3"},
                },
                {
                    "deviceId": 11,
                    "description": "Front door",
                    "category": "Lock",
                    "controllerType": "Lock",
                    "deviceModelId": 13,
                    "isOnline": True,
                    "deviceUS": "x2",
                    "deviceParameters": {
                        "state": 1,
                        "keyCode": "secret",
                        "lowBattery": False,
                        "parentDeviceId": 10,
                    },
                },
            ],
        },
    ],
}


def test_parse_devices():
    devs = {d.device_id: d for d in api.parse_devices(ACCOUNT)}
    assert devs[10].is_gateway and not devs[10].is_lock
    assert devs[10].firmware == "1.2.3"
    lock = devs[11]
    assert lock.is_lock and lock.is_locked is True and lock.raw_state == "1"
    assert lock.parent_id == 10 and lock.low_battery is False and lock.home_name == "House"


@pytest.mark.parametrize(
    "raw,expected", [("1", True), ("2", False), ("0", None), ("255", None), (None, None)]
)
def test_lock_state(raw, expected):
    acc = {
        "homeList": [
            {
                "homeId": 1,
                "deviceList": [
                    {"deviceId": 1, "category": "Lock", "deviceParameters": {"state": raw}}
                ],
            }
        ]
    }
    assert api.parse_devices(acc)[0].is_locked is expected


def test_write_markers_detected():
    assert api.find_write_markers(ACCOUNT) == []
    dirty = {"homeList": [{"homeUS": "0", "deviceList": [{"deviceUS": "-1"}]}]}
    assert api.find_write_markers(dirty) == [
        ".homeList[0].homeUS",
        ".homeList[0].deviceList[0].deviceUS",
    ]


NO_SESSION: Any = None  # the fakes never touch the network


class FakeClient(api.YaleConnectClient):
    def __init__(self) -> None:
        super().__init__(NO_SESSION, "e", "p", "id", token="t")
        self.calls: list[str] = []
        self.logins = 0

    async def _post(self, path: str, body: Any) -> Any:
        self.calls.append(path)
        if path == "Account/Login":
            self.logins += 1
            return {"accessToken": "new", "accountData": ACCOUNT}
        if path == "App/SyncAccount":
            return {"status": {"code": "200"}, "account": ACCOUNT}
        raise AssertionError(f"unexpected endpoint {path}")


@pytest.mark.asyncio
async def test_sync_never_sends_write_markers():
    c = FakeClient()
    c.account = {"homeList": [{"homeUS": "0"}]}
    await c.sync()
    assert c.calls == ["Account/Login"]  # refused to send dirty account


@pytest.mark.asyncio
async def test_sync_clean_account_and_only_read_endpoints():
    c = FakeClient()
    await c.sync()  # no account yet -> login
    await c.sync()
    assert c.calls == ["Account/Login", "App/SyncAccount"]
    assert not any("Lock" in p and "Unlock" in p for p in c.calls)


def test_client_has_no_command_methods():
    src = (ROOT / "custom_components" / "yale_connect" / "api.py").read_text()
    assert "DoorlockLockUnlock" not in src and "SwitchLockUnlock" not in src


# --- history ---------------------------------------------------------------

from datetime import UTC, date, datetime, timedelta, timezone

BRT = timezone(timedelta(hours=-3))


def test_parse_home_tz():
    assert api.parse_home_tz("BRA: UTC-3 Sao Paulo") == BRT
    assert api.parse_home_tz("UTC+5:30 India") == timezone(timedelta(hours=5, minutes=30))
    assert api.parse_home_tz("") is None and api.parse_home_tz(None) is None


def test_parse_homes():
    acc = {
        "homeList": [
            {
                "homeId": 7,
                "description": "H",
                "roleId": 1,
                "timeZoneDescription": "BRA: UTC-3 Sao Paulo",
            }
        ]
    }
    (home,) = api.parse_homes(acc)
    assert home.home_id == 7 and home.role_id == 1 and home.tz == BRT


def test_parse_access_records_sorted_and_aware():
    items = [
        {
            "deviceId": 1,
            "deviceDescription": "Door",
            "category": "Lock",
            "operationDateTime": "2026-12-15T15:06:26",
            "statusId": 1,
            "statusName": "Trancada",
            "sourceName": "manualmente",
            "reasonName": "Chave/Tranqueta",
            "userName": "",
        },
        {
            "deviceId": 1,
            "deviceDescription": "Door",
            "category": "Lock",
            "operationDateTime": "2026-12-15T15:04:28",
            "statusId": 2,
            "statusName": "Aberta",
            "sourceName": "pelo teclado",
            "reasonName": "",
            "userName": "Guest",
        },
        {"broken": True},
    ]
    recs = api.parse_access_records(items, BRT)
    assert [r.is_locked for r in recs] == [False, True]  # oldest first
    assert recs[0].time == datetime(2026, 12, 15, 18, 4, 28, tzinfo=UTC)
    assert recs[0].user == "Guest" and recs[0].key != recs[1].key


def test_parse_alerts_utc():
    items = [
        {
            "notificationID": 5,
            "deviceID": 1,
            "title": "Door",
            "body": "Porta forçada com fechadura trancada",
            "notificationReasonID": 6,
            "createdOnUTC": "2026-12-12T15:52:22.167",
            "unread": False,
        }
    ]
    (alert,) = api.parse_alerts(items)
    assert alert.reason_id == 6 and alert.time.tzinfo is UTC and alert.time.hour == 15


class HistoryClient(FakeClient):
    async def _post(self, path: str, body: Any) -> Any:
        self.calls.append(path)
        if path == api.EP_ACCESS_REGISTERS:
            assert body == {"homeId": 2, "date": {"year": 2026, "month": 12, "day": 15}}
            return []
        if path == api.EP_NOTIFICATIONS:
            assert body == {}
            return []
        return await super()._post(path, body)


@pytest.mark.asyncio
async def test_history_requests():
    c = HistoryClient()
    assert await c.get_access_records(2, date(2026, 12, 15), BRT) == []
    assert await c.get_alerts() == []


@pytest.mark.asyncio
async def test_allowlist_blocks_write_endpoints():
    c = api.YaleConnectClient(NO_SESSION, "e", "p", "id", token="t")
    for path in (
        "DoorLock/DoorlockLockUnlock",
        "Device/SwitchLockUnlock",
        "Account/UpdateMobileInformation",
        "Notification/MarkNotificationAsRead",
    ):
        with pytest.raises(api.YaleConnectError, match="non-allowlisted"):
            await c._post(path, {})
