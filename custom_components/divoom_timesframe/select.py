"""Select platform (watchface) for the Divoom TimesFrame integration."""

from __future__ import annotations

import logging

import requests

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from homeassistant.components.select import SelectEntity

from .const import DOMAIN
from . import device_info

_LOGGER = logging.getLogger(__name__)

CLOUD_URL = "https://appin.divoom-gz.com/Channel/MyClockGetList"
# Watchface list API docs: https://docin.divoom-gz.com/web/#/5/360


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    data = hass.data[DOMAIN][entry.entry_id]
    device_id = entry.data["device_id"]
    clocks = await _fetch_clocks(hass, device_id)

    # If the cloud did not answer, fall back to a placeholder so the entity still exists.
    if not clocks:
        clocks = {"Default Face": 1}

    async_add_entities([DivoomClockSelect(data["coordinator"], data["frame"], clocks)], True)


async def _fetch_clocks(hass: HomeAssistant, device_id: str) -> dict[str, int]:
    """Fetch the user's watchface list from the Divoom cloud."""

    def _get() -> dict:
        params = {"DeviceId": device_id, "StartNum": 1, "EndNum": 100, "DeviceType": "Frame"}
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        response = requests.get(CLOUD_URL, params=params, headers=headers, timeout=15)
        response.raise_for_status()
        return response.json()

    try:
        data = await hass.async_add_executor_job(_get)
    except (requests.RequestException, ValueError) as err:
        _LOGGER.warning("Divoom: failed to fetch clock list: %s", err)
        return {}

    if data.get("ReturnCode") != 0:
        _LOGGER.warning("Divoom cloud API error: %s", data.get("ReturnMessage"))
        return {}

    clocks: dict[str, int] = {}
    for item in data.get("ClockList", []):
        name, clock_id = item.get("ClockName"), item.get("ClockId")
        if name and clock_id is not None:
            clocks[name] = int(clock_id)
    _LOGGER.info("Divoom: loaded %d watchfaces from the cloud", len(clocks))
    return clocks


class DivoomClockSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "divoom_clock"
    _attr_icon = "mdi:clock-outline"

    def __init__(self, coordinator, frame, clocks: dict[str, int]) -> None:
        super().__init__(coordinator)
        self._frame = frame
        self._clocks = clocks
        self._attr_device_info = device_info(coordinator.config_entry)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_clock_select"
        self._attr_options = list(clocks.keys())
        self._attr_current_option = self._attr_options[0] if self._attr_options else None

    async def async_select_option(self, option: str) -> None:
        clock_id = self._clocks.get(option)
        if clock_id is None:
            return
        try:
            await self._frame.set_clock(clock_id)
        except HomeAssistantError:
            return
        self._attr_current_option = option
        self.async_write_ha_state()