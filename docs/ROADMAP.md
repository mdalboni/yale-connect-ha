# Roadmap

Current status: **v0.1, read-only.** The integration provides lock state, battery,
connectivity, firmware updates, the usage log and alerts, by polling every 30 s.

The guiding rule is that nothing writes to the account or touches a device until the
feature has been planned, put behind an explicit opt-in, and tested while someone is
physically at the door.

---

## Phase 1: Hardening the read-only integration

- [ ] Install on a real Home Assistant and check that the entities and events work end to end.
- [ ] Add a diagnostics download (`diagnostics.py`) that redacts `keyCode`, e-mails, names and serials.
- [ ] Add an options flow for the scan interval (15–300 s).
- [ ] Map `notificationReasonID` values to readable names. So far only 6 (door forced) is known.
- [ ] Turn localized `sourceName`/`reasonName` values into stable enums, such as `keypad`, `fingerprint`, `key`, `app`, `auto_lock`.
- [ ] Add an `event` entity per lock (HA `EventEntity`), alongside or instead of bus events.
- [ ] Back off when the cloud fails (exponential retry, then mark the integration as having a problem).
- [ ] Add config-flow and coordinator tests with `pytest-homeassistant-custom-component`.
- [ ] Publish the repository with HACS validation and hassfest in CI.

## Phase 2: Write support (lock / unlock)

**Prerequisite:** someone is at the door during every test.

### 2.1 Research (no device changes)
- [ ] Confirm the `DoorLock/DoorlockLockUnlock` request and response shape by watching the app with a MITM proxy while the owner operates the door by hand.
- [ ] Confirm which `status` values mean success, timeout or device offline.
- [ ] Measure how long it takes for `deviceParameters.state` to change after a command.
- [ ] Find out whether `entryCode` must be the owner's `keyCode` or can be any valid user code. This affects the audit trail: which user appears in the usage log.
- [ ] Check the Wi-Fi lock path (`category` Wi-Fi lock) as opposed to the Zigbee-behind-hub path.

### 2.2 Implementation
- [ ] Add a separate `commands` module with its own allowlist, so the read-only client stays read-only.
- [ ] Add a config-entry option **"Enable lock control"**, off by default. When it is off, no `lock` entity is created and the command code is never reached.
- [ ] Add a `lock` entity:
  - `async_lock` and `async_unlock` call `DoorlockLockUnlock` with `isLocked` true or false.
  - Show `is_locking` / `is_unlocking` while the command is pending, refresh right away, and poll quickly (2 s for 30 s) until the state matches.
  - Show the result in the UI: a timeout raises `HomeAssistantError` with a clear message.
  - Optionally require a code (`code_format`) before unlocking from HA.
- [ ] Never retry an unlock automatically.
- [ ] Log every command (who triggered it in HA and when) to the HA logbook.

### 2.3 Testing
- [ ] Unit tests with mocked responses for success, timeout, offline and wrong home.
- [ ] Manual test with a person at the door: lock, unlock, lock with the hub offline, and lock with the door open.

## Phase 3: Faster updates

These options are listed from most to least robust:
1. **A local door contact sensor** (Zigbee) on the same Home Assistant. It is real time, does not depend on the cloud, and detects the door actually opening.
2. **Android Companion app "last notification" sensor**, which turns Yale app notifications into HA events with no reverse engineering. It depends on the phone being online.
3. **Adaptive polling**: poll faster after activity and slower when the house is idle.
4. **FCM push**: register HA as a push client (as the Ring integration does). This needs the app's Firebase configuration from the APK and an `UpdateMobileInformation` write to the account. It is fragile and a gray area, so it is lowest priority.
5. **Local Zigbee**: pair the lock module directly with ZHA or Zigbee2MQTT. The lock then leaves the Yale hub and app.

MQTT (`App/GetMqttConfiguration`) is ruled out because it returns shared camera
credentials.

## Phase 4: Other device types (when hardware is available)

| Feature | Endpoints | Notes |
|---|---|---|
| Curtains / blinds (`cover`) | `Curtain/SetPositionCurtain`, `Curtain/SetPositionStepCurtain` | Read state from `SyncAccount`. Writes need phase-2 style safeguards. |
| Switches (`switch`) | `Device/SwitchLockUnlock` | Electromagnetic controllers and gate openers. |
| Scenes (`scene`) | `UDP/ActivateScene` (local UDP) | `sceneList` in the account. |
| Cameras / doorbells | `Video/LiveStream`, WebRTC at `webrtc-prod.ycsvc.com` | Large effort. |
| Guest management | `SyncAccount` with `guestUS` markers | Writes to the account. Probably better left to the app. |

## Out of scope

- Account management (password, PIN, deleting the account).
- Firmware updates triggered from HA.
- Anything that uses shared or third-party credentials.
