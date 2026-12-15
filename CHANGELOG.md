# Changelog

## 0.1.0 (2026-12-15)

Initial release.

### Features

* Read-only Home Assistant integration for the Latin American Yale Connect app (ASSA ABLOY):
  lock state, low battery, connectivity and firmware-update binary sensors; last activity
  (usage log) and last alert sensors; `yale_connect_activity` and `yale_connect_alert` events.
* Read-only API client that only calls an allowlist of four endpoints and never sends
  pending changes through `App/SyncAccount`.
* Standalone read-only probe script (`make probe`).
* Requires Home Assistant 2026.12 or newer.
