"""Number platform (brightness) for the Divoom TimesFrame integration."""

from __future__ import annotations

import logging

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from . import device_info

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([DivoomBrightness(data["coordinator"], data["frame"])], True)


class DivoomBrightness(CoordinatorEntity, NumberEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "divoom_brightness"
    _attr_icon = "mdi:brightness-6"
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, frame) -> None:
        super().__init__(coordinator)
        self._frame = frame
        self._attr_device_info = device_info(coordinator.config_entry)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_brightness"

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        value = self.coordinator.data.get("Brightness")
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        try:
            await self._frame.set_brightness(value)
        except HomeAssistantError:
            return
        self.coordinator.async_set_updated_data({**(self.coordinator.data or {}), "Brightness": int(value)})