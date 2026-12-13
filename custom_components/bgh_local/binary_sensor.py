"""Eco, Sleep y Display: solo lectura.

No hay forma conocida de mandarlos por WiFi, y el aire no informa su estado. Se siguen
con los códigos del control remoto que publica el módulo (IR-CMD), así Home Assistant
sabe si los activaste con el control. Es un estado deducido, no leído del aire.
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import BghLocalConfigEntry
from .entity import BghLocalEntity

SENSORS = (
    ("eco", "Eco", "mdi:leaf"),
    ("sleep", "Sleep", "mdi:power-sleep"),
    ("led", "Display", "mdi:led-on"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: BghLocalConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(BghLocalExtraSensor(entry.runtime_data, entry, *s) for s in SENSORS)


class BghLocalExtraSensor(BghLocalEntity, BinarySensorEntity, RestoreEntity):
    def __init__(self, client, entry: BghLocalConfigEntry, key: str, name: str, icon: str) -> None:
        super().__init__(client, entry, key)
        self._key = key
        self._attr_name = name
        self._attr_icon = icon

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None and last.state in ("on", "off"):
            self._client.set_extra(self._key, last.state == STATE_ON, notify=False)
        self.async_on_remove(self._client.add_listener(self._update))

    @callback
    def _update(self) -> None:
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        return self._client.extras[self._key]

    @property
    def extra_state_attributes(self) -> dict:
        return {"origen": "deducido del control remoto"}
