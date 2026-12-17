"""Constants for Beacon Access."""

DOMAIN = "beacon_access"
STORAGE_KEY = "beacon_access"
STORAGE_VERSION = 1

PANEL_URL = "beacon-access"
STATIC_URL = "/beacon_access_static"
GUEST_PAGE_URL = "/beacon/g"
API_URL = "/beacon/api"

EVENT_ACTION = "beacon_access_action"

KINDS = ("toggle", "gate", "button", "boost")
ROLES = ("family", "guest")

DEFAULT_CHECKIN = "14:00"
DEFAULT_CHECKOUT = "11:00"
DEFAULT_BOOST_MINUTES = 90
GATE_COOLDOWN_SECONDS = 15
MAX_LOG = 500
BAD_TOKEN_LIMIT = 15
BAD_TOKEN_WINDOW = 600
