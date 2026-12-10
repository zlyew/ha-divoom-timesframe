"""Config flow for the Divoom TimesFrame integration."""

from __future__ import annotations

import logging
from typing import Any

import requests
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_DEVICE_ID, CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
import homeassistant.helpers.config_validation as cv

from .const import DEFAULT_PORT, DISCOVERY_TIMEOUT, DISCOVERY_URL, DOMAIN, REQUEST_TIMEOUT

_LOGGER = logging.getLogger(__name__)

MANUAL_CHOICE = "manual"

MANUAL_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): cv.string,
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): cv.port,
        vol.Required(CONF_DEVICE_ID): cv.string,
    }
)


async def async_discover_frames(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Ask the Divoom cloud for frames visible on this network."""

    def _get() -> dict:
        response = requests.get(
            DISCOVERY_URL, headers={"Accept": "application/json"}, timeout=DISCOVERY_TIMEOUT
        )
        response.raise_for_status()
        return response.json()

    try:
        data = await hass.async_add_executor_job(_get)
    except (requests.RequestException, ValueError) as err:
        _LOGGER.debug("Divoom discovery failed: %s", err)
        return []

    if data.get("ReturnCode") != 0:
        _LOGGER.debug("Divoom discovery error: %s", data.get("ReturnMessage"))
        return []

    frames = [
        device
        for device in data.get("DeviceList", [])
        if device.get("DevicePrivateIP") and device.get("DeviceId") is not None
    ]
    _LOGGER.debug("Divoom discovery found %d device(s)", len(frames))
    return frames


def frame_label(device: dict[str, Any]) -> str:
    return f"{device.get('DeviceName', 'Divoom')} ({device['DevicePrivateIP']})"


class DivoomFlowHandler(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._frames: list[dict[str, Any]] = []
        self._labels: dict[str, dict[str, Any]] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        # Try discovery first; fall back to the manual form when it finds nothing.
        self._frames = await async_discover_frames(self.hass)
        self._labels = {frame_label(frame): frame for frame in self._frames}

        if not self._frames:
            return await self.async_step_manual()

        options = list(self._labels.keys()) + [MANUAL_CHOICE]
        if user_input is not None:
            choice = user_input.get("device")
            if choice == MANUAL_CHOICE:
                return await self.async_step_manual()
            frame = self._labels.get(choice)
            if frame is None:
                return self.async_abort(reason="unknown")
            return await self._async_create_entry(
                host=frame["DevicePrivateIP"],
                port=DEFAULT_PORT,
                device_id=str(frame["DeviceId"]),
                title=frame.get("DeviceName", "TimesFrame"),
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("device"): vol.In(options)}),
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            port = user_input.get(CONF_PORT, DEFAULT_PORT)
            url = f"http://{host}:{port}/divoom_api"

            def _probe() -> bool:
                response = requests.get(
                    url, json={"Command": "Channel/GetOnOffScreen"}, timeout=REQUEST_TIMEOUT
                )
                response.raise_for_status()
                return True

            try:
                await self.hass.async_add_executor_job(_probe)
            except (requests.RequestException, ValueError):
                _LOGGER.exception("Could not reach the TimesFrame at %s:%s", host, port)
                errors["base"] = "cannot_connect"
            else:
                return await self._async_create_entry(
                    host=host, port=port, device_id=user_input[CONF_DEVICE_ID], title=None
                )

        return self.async_show_form(step_id="manual", data_schema=MANUAL_SCHEMA, errors=errors)

    async def _async_create_entry(
        self, host: str, port: int, device_id: str, title: str | None
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(f"{host}:{port}")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"{title or 'TimesFrame'} ({host})",
            data={CONF_HOST: host, CONF_PORT: port, CONF_DEVICE_ID: device_id},
        )