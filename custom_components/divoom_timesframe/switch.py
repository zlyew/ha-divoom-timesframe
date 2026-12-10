"""Switch platform for the Divoom TimesFrame integration."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from . import device_info


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([DivoomScreenSwitch(data["coordinator"], data["frame"])], True)


class DivoomScreenSwitch(CoordinatorEntity, SwitchEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "divoom_screen"
    _attr_icon = "mdi:television"

    def __init__(self, coordinator, frame) -> None:
        super().__init__(coordinator)
        self._frame = frame
        self._attr_device_info = device_info(coordinator.config_entry)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_screen"

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get("OnOff") == 1

    async def async_turn_on(self, **kwargs) -> None:
        try:
            await self._frame.set_screen(True)
        except HomeAssistantError:
            return
        self.coordinator.async_set_updated_data({**(self.coordinator.data or {}), "OnOff": 1})

    async def async_turn_off(self, **kwargs) -> None:
        try:
            await self._frame.set_screen(False)
        except HomeAssistantError:
            return
        self.coordinator.async_set_updated_data({**(self.coordinator.data or {}), "OnOff": 0})