DOMAIN = "divoom_timesframe"

DEFAULT_PORT = 9000
DEFAULT_NAME = "TimesFrame"
SCAN_INTERVAL = 30
REQUEST_TIMEOUT = 5
DISCOVERY_TIMEOUT = 8
# Divoom cloud endpoint listing devices visible from this network's public IP.
# Same endpoint the official Divoom MCP server uses for LAN discovery.
DISCOVERY_URL = "https://app.divoom-gz.com/Device/ReturnSameLANDevice"