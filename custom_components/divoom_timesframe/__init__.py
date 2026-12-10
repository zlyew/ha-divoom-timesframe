"""The Divoom TimesFrame integration."""

from __future__ import annotations

import logging
from datetime import timedelta

import requests
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID, CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DEFAULT_PORT, DOMAIN, REQUEST_TIMEOUT, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["switch", "number", "select", "button"]


def device_info(entry: ConfigEntry) -> dict:
    """Device registry info so entities group under one TimesFrame device."""
    return {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": entry.title,
        "manufacturer": "Divoom",
        "model": "TimesFrame",
        "configuration_url": f"http://{entry.data[CONF_HOST]}:{entry.data.get(CONF_PORT, DEFAULT_PORT)}",
        "suggested_area": "Living Room",
    }

SERVICE_SEND_DANMAKU = "send_danmaku"


class DivoomFrame:
    """Thin client for the Divoom TimesFrame local HTTP API."""

    def __init__(self, hass: HomeAssistant, host: str, port: int, device_id: str) -> None:
        self.hass = hass
        self.device_id = device_id
        self.url = f"http://{host}:{port}/divoom_api"

    async def command(self, payload: dict) -> dict:
        """Send a command to the frame and return the parsed JSON reply."""

        def _send() -> dict:
            response = requests.get(self.url, json=payload, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return response.json()

        try:
            return await self.hass.async_add_executor_job(_send)
        except (requests.RequestException, ValueError) as err:
            raise UpdateFailed(f"Error communicating with {self.url}: {err}") from err

    async def get_state(self) -> dict:
        """Read screen on/off and brightness from the device."""
        on_off = await self.command({"Command": "Channel/GetOnOffScreen"})
        brightness = await self.command({"Command": "Sys/GetBrightness"})
        state = dict(on_off or {})
        if isinstance(brightness, dict):
            state.update(brightness)
        return state

    async def set_screen(self, on: bool) -> None:
        await self.command({"Command": "Channel/OnOffScreen", "OnOff": 1 if on else 0})

    async def set_brightness(self, value: int) -> None:
        await self.command({"Command": "Channel/SetBrightness", "Brightness": int(value)})

    async def set_clock(self, clock_id: int) -> None:
        await self.command({"Command": "Channel/SetClockSelectId", "ClockId": int(clock_id)})

    async def reboot(self) -> None:
        await self.command({"Command": "Device/SysReboot"})

    async def send_danmaku(self, message: str, color: str | list[int]) -> None:
        if isinstance(color, (list, tuple)):
            color = "#%02x%02x%02x" % tuple(color[:3])
        payload = {
            "Command": "Danmaku/SendText",
            "DeviceId": int(self.device_id),
            "Text": message[:100],
            "TextColor": color,
            "UserId": 1,
        }

        def _send() -> None:
            response = requests.post(self.url, json=payload, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()

        try:
            await self.hass.async_add_executor_job(_send)
        except (requests.RequestException, ValueError) as err:
            raise HomeAssistantError(f"Error sending Danmaku to Divoom: {err}") from err


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    frame = DivoomFrame(
        hass,
        entry.data[CONF_HOST],
        entry.data.get(CONF_PORT, DEFAULT_PORT),
        entry.data[CONF_DEVICE_ID],
    )

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name="divoom_timesframe_status",
        update_method=frame.get_state,
        update_interval=timedelta(seconds=SCAN_INTERVAL),
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "coordinator": coordinator,
        "frame": frame,
    }

    if not hass.services.has_service(DOMAIN, SERVICE_SEND_DANMAKU):

        async def async_handle_send_danmaku(call: ServiceCall) -> None:
            for data in hass.data[DOMAIN].values():
                await data["frame"].send_danmaku(call.data["message"], call.data.get("color", "#FFFFFF"))

        hass.services.async_register(
            DOMAIN,
            SERVICE_SEND_DANMAKU,
            async_handle_send_danmaku,
            schema=vol.Schema(
                {
                    vol.Required("message"): cv.string,
                    vol.Optional("color", default="#FFFFFF"): vol.Any(cv.string, vol.All([vol.Coerce(int)], [vol.Length(3, 3)])),
                }
            ),
        )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, SERVICE_SEND_DANMAKU)
    return unload_ok