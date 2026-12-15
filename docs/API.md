# Yale Connect (LatAm) — Cloud API

Reverse-engineered on 2026-12-15 from the web app at
`https://weblogin.connectservices.assaabloy.com`. The web app is built with
Ionic/Capacitor and shares its code with the Android app `com.assaabloy.yaleconnect`.

Legend: ✅ verified with a real call · 📄 read from the JS bundle, not tested yet ·
⛔ write operation, not implemented (see [ROADMAP.md](ROADMAP.md)).

## Base URL

```
https://api.connectservices.assaabloy.com/api/YaleConnect/
```

The app can override this URL through the GrowthBook feature flag `environment-api-url`.
In practice it is the URL above.

## Headers ✅

| Header              | Value |
|---------------------|-------|
| `brandPlatformGUID` | `A46A26A6-2AE7-11ED-A261-0242AC120002.3939e0f2-08e5-4bb1-b3a6-ddb1183666d3`. An app constant built as `brandToken.platformToken`; brandId 1 = Yale Connect. |
| `access-token`      | Session token (a 36-character GUID) returned by the login call. |
| `Content-Type`      | `application/json` |

App-level status codes (`status.code`): `"200"` OK, `"100"` error, `"101"` device
offline, `"22"` wrong home.

## Authentication

### `POST Account/Login` ✅
```json
{
  "email": "...",
  "password": "...",
  "mobileInformation": {
    "os": "Home Assistant",
    "information": "Home Assistant",
    "appVersion": "browser",
    "pushToken": "",
    "UUID": "<stable per-installation UUID>"
  }
}
```
Response: `{ "accessToken": "<guid>", "accountData": { ...account... } }`.
The app stores the token and reuses it, so the token does not seem to expire on its own.
Logout is `Account/AppLogout`.

## State

### `POST App/SyncAccount` ✅
The request body is the whole account object (the same `accountData` that login returns).
The response is `{ "status": { "code": "200" }, "account": { ...updated account... } }`.

`SyncAccount` is also how the app writes data. To write, it sets the `*US`
("update status") fields to `"1"` (create), `"0"` (update), `"-1"` (delete) or
`"-2"` (force delete). Any other value in those fields is a version stamp issued by the
server. Sending the account back unchanged is a pure refresh. The client refuses to
send an account that contains any of those four markers.

Relevant structure:
```
account
 └─ homeList[]: homeId, description, roleId (1 = owner), timeZoneDescription ("BRA: UTC-3 Sao Paulo")
     └─ deviceList[]: deviceId, description, category, controllerType,
                      deviceModelId, isOnline, newFirmwareAvailable
         └─ deviceParameters:
              state         "1" = locked, "2" = unlocked, "0" or "255" = unknown
              keyCode       code the app sends as entryCode in lock/unlock commands (secret)
              lowBattery    bool (Zigbee locks behind the hub)
              batteryLevel  0-100 (Wi-Fi locks only)
              capabilities  e.g. ["ZigBee","EntryCode","3CharUserID"] or ["T433","ZigBee","Wifi","QR"] for the hub
              parentDeviceId, reportedZigbeeId, reportedSerial, endpointIndex, firmwareVersion
```
`timeZoneOffset` is always 0 and cannot be used. Parse `timeZoneDescription` instead.

Categories seen on a real account: `Gateway` (the hub, controllerType `Hub`) and `Lock`
(controllerType `Lock`). Other categories that appear in the code: Wi-Fi lock, `Curtain`,
`Blind`, `Camera`, `Doorbell`, `Safe`, `Switch`, electromagnetic controller.

## History

### `POST AccessControl/GetAccessRegistersForHome` ✅
This is the usage log ("Registros de Uso"). The app shows it only to home owners.
```json
{ "homeId": 123, "date": { "year": 2026, "month": 12, "day": 15 } }
```
It returns an array covering that day, newest first:
```json
{
  "category": "Lock", "deviceDescription": "Front door", "deviceId": 456,
  "operationDateTime": "2026-12-15T15:04:28",
  "platformId": 1, "platformName": "Yale Connect",
  "statusId": 2, "statusName": "Aberta",
  "sourceName": "pelo teclado", "reasonName": "", "userName": "Guest name"
}
```
- `operationDateTime` is in the home's local time and carries no offset.
- `statusId` 1 = locked and 2 = unlocked/opened. The status, source and reason names are
  localized text, for example *manualmente*, *pelo teclado*, *com impressão digital*,
  *Chave/Tranqueta*.
- A request with only `{homeId}` returns HTTP 500.

### `POST Notification/EnumNotifications` ✅
The request body is `{}`. It returns the account's notifications. It does not mark them
as read; `MarkNotificationAsRead` does that.
```json
{
  "accountID": 1, "deviceID": 456, "notificationID": 789,
  "title": "Front door", "body": "Porta forçada com fechadura trancada",
  "notificationReasonID": 6,
  "createdOnUTC": "2026-12-12T15:52:22.167", "eventTimeOnLocal": "2026-12-12T12:52:22.167",
  "unread": false
}
```
`notificationReasonID` 6 = door forced while locked. Other IDs are unknown yet.

### Other history endpoints 📄
- `GET Notification/GetAlarmsByDeviceID?DeviceID=` returned HTTP 404 in testing.
- `POST Notification/GetAlarmsByDate` takes `{ deviceId, dateFrom, dateTo }`. It is used for cameras.

## Commands ⛔ (not implemented)

### `POST DoorLock/DoorlockLockUnlock` 📄
```json
{ "deviceId": 123, "isLocked": true, "entryCode": "<deviceParameters.keyCode>" }
```
`isLocked: true` locks the door and `false` unlocks it. The call succeeds when
`status == 0`. An error message containing "Timeout" or "Unexpected" means the hub did not
answer in time.

### `POST Device/SwitchLockUnlock` 📄
Body: `{ "deviceId": 123, "endpointAddress": "2" }`. Used for switch and controller devices.

## Real-time updates

- The phone app receives Firebase Cloud Messaging pushes (sender ID `1056019040157`).
  It registers its push token through `Account/UpdateMobileInformation`
  (`mobileInformation.pushToken`). Pushes are either visible notifications or silent
  pushes with `serialsForAccounts`, which trigger a resync.
- The web app gets no pushes and polls instead.
- `App/GetMqttConfiguration` returns shared broker credentials
  (`mqtt-prd.ycsvc.com:8883`) that the cameras use. **Do not use them.**

## Other endpoints found

- `Account/*`: ChangePassword, GetIntegrationsStatus, GetSecurityProperties, ValidateSecurityPin, …
- `App/*`: GetConfiguration ✅, GetLiterales, EnumTimeZones, GetHubCloudIP
- `Curtain/*`, `Video/*`, `Doorlock/GetAllDoorlockModels`, `Device/GetDeviceCategories?brandId=1`
