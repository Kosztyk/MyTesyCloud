"""Constants for the mytesy integration."""

DOMAIN = "mytesy"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_USER_ID = "user_id"

DEFAULT_SCAN_INTERVAL = 30  # seconds

TESY_API_BASE = "https://ad.mytesy.com/rest"
TESY_ORIGIN = "https://v4.mytesy.com"
TESY_LANG = "en"

TESY_MQTT_HOST = "mqtt.tesy.com"
TESY_MQTT_PORT = 8083
TESY_MQTT_USERNAME = "client1"
TESY_MQTT_PASSWORD = "123"
TESY_MQTT_VERSION = "v1"

CONVECTOR_MIN_TEMPERATURE = 10
CONVECTOR_MAX_TEMPERATURE = 30

TESY_STATE_STALE_MINUTES = 10
