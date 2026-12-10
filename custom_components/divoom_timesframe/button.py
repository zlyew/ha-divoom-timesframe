"""Button platform for the Divoom TimesFrame integration."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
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
    async_add_entities([DivoomRebootButton(data["coordinator"], data["frame"])], True)


class DivoomRebootButton(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True
    _attr_device_class = "restart"
    _attr_translation_key = "divoom_reboot"
    _attr_icon = "mdi:restart"

    def __init__(self, coordinator, frame) -> None:
        super().__init__(coordinator)
        self._frame = frame
        self._attr_device_info = device_info(coordinator.config_entry)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_reboot"

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    async def async_press(self) -> None:
        try:
            await self._frame.reboot()
        except HomeAssistantError:
            return