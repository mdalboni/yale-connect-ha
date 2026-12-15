# /// script
# requires-python = ">=3.12"
# dependencies = ["aiohttp>=3.9"]
# ///
"""Read-only probe of the Yale Connect cloud API.

Run:  uv run scripts/probe.py            (prompts for e-mail and password)
      uv run scripts/probe.py --dump     (also writes probe-output.json, redacted)

It logs in, lists homes/devices, does one SyncAccount refresh, then prints
today's usage log and the latest alerts.
It NEVER sends lock/unlock commands. The token and password are never printed.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime
import getpass
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any
import uuid

import aiohttp

ROOT = Path(__file__).resolve().parent.parent
# Load api.py directly so this script does not need Home Assistant installed.
_spec = importlib.util.spec_from_file_location(
    "yale_api", ROOT / "custom_components" / "yale_connect" / "api.py"
)
if _spec is None or _spec.loader is None:
    raise ImportError("Cannot load custom_components/yale_connect/api.py")
api = importlib.util.module_from_spec(_spec)
sys.modules["yale_api"] = api
_spec.loader.exec_module(api)

SENSITIVE = {
    "keyCode",
    "email",
    "phone",
    "firstName",
    "lastName",
    "displayName",
    "accessToken",
    "accessPin",
    "deviceToken",
    "latitude",
    "longitude",
    "physicalAddress",
    "ssid",
    "reportedSerial",
    "userID",
    "password",
}


def redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("<redacted>" if k in SENSITIVE and v not in (None, "") else redact(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


def show_devices(devices: list[Any]) -> None:
    if not devices:
        print("  (no devices)")
    for d in devices:
        state = {True: "LOCKED", False: "UNLOCKED", None: "unknown"}[d.is_locked]
        line = f"  [{d.home_name}] {d.name}  category={d.category} online={d.online}"
        if d.is_lock:
            line += f"  state={state} (raw={d.raw_state}) low_battery={d.low_battery}"
        if d.battery_level is not None:
            line += f" battery={d.battery_level}%"
        print(line)


async def run(email: str, password: str) -> dict[str, Any]:
    """Run the read-only probe and return the refreshed account."""
    async with aiohttp.ClientSession() as session:
        client = api.YaleConnectClient(
            session, email, password, str(uuid.uuid4()), client_name="probe script"
        )
        account: dict[str, Any] = await client.login()
        print("\nLogin OK. Devices:")
        show_devices(api.parse_devices(account))

        print("\nSyncAccount (refresh)...")
        account = await client.sync()
        devices = api.parse_devices(account)
        print("SyncAccount OK. Devices:")
        show_devices(devices)

        for home in api.parse_homes(account):
            if not any(d.home_id == home.home_id and d.is_lock for d in devices):
                continue
            tz = home.tz or datetime.now().astimezone().tzinfo
            today = datetime.now(tz).date()
            records = await client.get_access_records(home.home_id, today, tz)
            print(f"\nUsage log for {home.name} on {today} ({len(records)} entries):")
            for r in records[-10:]:
                print(
                    f"  {r.time:%H:%M:%S}  {r.device_name}: {r.status} | {r.source} "
                    f"{r.reason} | {r.user or '-'}"
                )

        alerts = await client.get_alerts()
        print(f"\nLatest alerts ({len(alerts)} total):")
        for a in alerts[-5:]:
            print(
                f"  {a.time.astimezone():%Y-%m-%d %H:%M:%S}  {a.title}: {a.body} "
                f"(reason {a.reason_id})"
            )
        return account


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", action="store_true")
    args = parser.parse_args()

    email = input("Yale Connect e-mail: ").strip()
    password = getpass.getpass("Password (hidden): ")
    try:
        account = asyncio.run(run(email, password))
    except api.YaleConnectError as err:
        print(f"\nERROR: {type(err).__name__}: {err}")
        sys.exit(1)

    if args.dump:
        out = ROOT / "probe-output.json"
        out.write_text(json.dumps(redact(account), indent=2, ensure_ascii=False))
        print(f"\nRedacted account saved to {out}")


if __name__ == "__main__":
    main()
