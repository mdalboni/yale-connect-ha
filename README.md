# Yale Connect (LatAm) for Home Assistant

A **read-only** custom integration for the Latin American **Yale Connect** app
(ASSA ABLOY, `connectservices.assaabloy.com`). This is a different ecosystem from
Yale Home / Yale Access / Yale Smart Living, which Home Assistant already supports.

It never sends commands to the lock. The client allowlists four read-only endpoints
(`Account/Login`, `App/SyncAccount`, `AccessControl/GetAccessRegistersForHome`,
`Notification/EnumNotifications`) and refuses to send an account payload that carries
pending changes.

> [!WARNING]
> **Unofficial project.** This integration is not affiliated with, endorsed by or
> supported by ASSA ABLOY or Yale. "Yale" and "Yale Connect" are trademarks of their
> respective owners. It relies on an undocumented cloud API that may change or stop
> working at any time, and your use of that API remains subject to the Yale Connect
> terms of service. Do not rely on it as your only security or alarm system.
> Use at your own risk.

## Entities

| Entity | Description |
|---|---|
| `binary_sensor` Lock | Lock state (*lock* device class: `on` = unlocked). Attribute `raw_state`. |
| `binary_sensor` Battery | Low battery (Zigbee locks behind the hub). |
| `binary_sensor` Connectivity / Update | Online and firmware update available (diagnostic). |
| `sensor` Battery | Battery % when the device reports it (Wi-Fi locks). |
| `sensor` Last activity | Timestamp of the latest usage-log entry; attributes `status`, `source`, `reason`, `user`, `locked`. |
| `sensor` Last alert | Timestamp of the latest app alert (e.g. *door forced while locked*); attributes `title`, `message`, `reason_id`. |

The integration polls the cloud every 30 s.

## Events

Use these events to build automations. They fire only for entries that are new since
Home Assistant started:

- `yale_connect_activity`: one per new usage-log entry. Data: `yale_device_id`, `device_name`, `time`, `locked`, `status`, `source`, `reason`, `user`.
- `yale_connect_alert`: one per new app notification. Data: `yale_device_id`, `title`, `message`, `reason_id`, `time`.

```yaml
automation:
  - alias: Yale door forced
    triggers:
      - trigger: event
        event_type: yale_connect_alert
    actions:
      - action: notify.mobile_app_my_phone
        data:
          title: "{{ trigger.event.data.title }}"
          message: "{{ trigger.event.data.message }}"
```

## Try the API first

```bash
make probe
```

The script prompts for your e-mail and password, prints homes, devices, today's usage
log and the latest alerts, and never prints the token. Use `make probe-dump` to also
write a redacted copy of the account to `probe-output.json`.

## Install

1. Copy `custom_components/yale_connect` into your Home Assistant `config/custom_components/`.
2. Restart Home Assistant.
3. Add the **Yale Connect (LatAm)** integration.

You can also install it with HACS by adding this repository as a custom repository
(public repositories only).

For a Home Assistant running in k3s and reachable over SSH, `make deploy` runs the checks,
copies the integration into the pod's `/config/custom_components` and restarts the pod.
`make ha-logs` shows the integration's log lines. Override `HA_SSH`, `HA_NAMESPACE` or
`HA_DEPLOYMENT` as needed.

## Development

Requires [uv](https://docs.astral.sh/uv/). Run `make` to list all targets.

```bash
make install    # Home Assistant, ruff, mypy, pytest into .venv
make format     # ruff format
make lint       # ruff format --check + ruff check
make typecheck  # mypy (strict)
make test       # pytest
make check      # lint + typecheck + test
```

## Docs

- [docs/API.md](docs/API.md): reverse-engineered API reference
- [docs/ROADMAP.md](docs/ROADMAP.md): roadmap, including write support (lock/unlock)

## License

[MIT](LICENSE)
