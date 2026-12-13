"""Botón de diagnóstico: escaneo WiFi (experimental). Muestra lo que responde el módulo."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.components.persistent_notification import async_create
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BghLocalConfigEntry
from .entity import BghLocalEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: BghLocalConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([BghLocalScanWifiButton(entry.runtime_data, entry)])


class BghLocalScanWifiButton(BghLocalEntity, ButtonEntity):
    _attr_name = "Buscar redes WiFi (prueba)"
    _attr_icon = "mdi:wifi-refresh"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, client, entry: BghLocalConfigEntry) -> None:
        super().__init__(client, entry, "scan_wifi")

    async def async_press(self) -> None:
        lines = await self._client.async_scan_wifi()
        text = "El módulo no respondió al escaneo." if not lines else "\n".join(lines)
        async_create(self.hass, text, title="BGH Local: escaneo WiFi", notification_id="bgh_local_scan")
