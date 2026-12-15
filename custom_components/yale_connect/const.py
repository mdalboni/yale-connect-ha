"""Constants for the Yale Connect integration."""

from datetime import timedelta

DOMAIN = "yale_connect"
MANUFACTURER = "Yale (ASSA ABLOY)"

CONF_INSTALLATION_ID = "installation_id"

SCAN_INTERVAL = timedelta(seconds=30)

# Home role that can see the usage log (owner/admin).
ROLE_ADMIN = 1

EVENT_ACTIVITY = f"{DOMAIN}_activity"
EVENT_ALERT = f"{DOMAIN}_alert"
