"""Botones: resincronizar swing/turbo y diagnóstico de redes WiFi."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.components.persistent_notification import async_create
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BghLocalConfigEntry
from .const import HVAC_TOGGLE_SWING, HVAC_TOGGLE_TURBO
from .client import async_at_read
from .entity import BghLocalEntity
from .protocol import describe_response, parse_scan_item


async def async_setup_entry(
    hass: HomeAssistant, entry: BghLocalConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    client = entry.runtime_data
    async_add_entities([
        BghLocalToggleButton(client, entry, "swing_toggle", "Alternar swing", "mdi:swap-vertical", HVAC_TOGGLE_SWING),
        BghLocalToggleButton(client, entry, "turbo_toggle", "Alternar turbo", "mdi:swap-horizontal", HVAC_TOGGLE_TURBO),
        BghLocalScanWifiButton(client, entry),
        BghLocalAtReadButton(client, entry),
    ])


class BghLocalToggleButton(BghLocalEntity, ButtonEntity):
    """Manda el toggle sin cambiar el estado guardado. Sirve para resincronizar si
    Home Assistant muestra el swing o el turbo al revés de cómo está el aire."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, client, entry, key, name, icon, command) -> None:
        super().__init__(client, entry, key)
        self._attr_name = name
        self._attr_icon = icon
        self._command = command

    async def async_press(self) -> None:
        await self._client.async_toggle(self._command)


def summarize_scan(packets: list[bytes]) -> str:
    if not packets:
        return ("**El módulo no respondió.** Probablemente solo acepta la vinculación desde "
                "su propia red WiFi (BGH...), no desde la red de casa.")
    nets: dict[str, dict] = {}
    others: list[bytes] = []
    for pkt in packets:
        if (item := parse_scan_item(pkt)) is None:
            others.append(pkt)
        elif item["ssid"] and (item["ssid"] not in nets or item["rssi"] > nets[item["ssid"]]["rssi"]):
            nets[item["ssid"]] = item
    lines = []
    if nets:
        lines.append(f"**El módulo respondió con {len(nets)} red(es).** Acepta la vinculación desde la red de casa.\n")
        lines += [f"- {n['ssid']} (señal {n['rssi']})" for n in sorted(nets.values(), key=lambda n: -n["rssi"])]
    else:
        lines.append("**El módulo respondió, pero no con una lista de redes.**")
    if others:
        lines.append("\nOtras respuestas:")
        lines += [f"- `{describe_response(p)}`" for p in others[:8]]
    return "\n".join(lines)


class BghLocalScanWifiButton(BghLocalEntity, ButtonEntity):
    _attr_name = "Buscar redes WiFi (prueba)"
    _attr_icon = "mdi:wifi-refresh"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, client, entry: BghLocalConfigEntry) -> None:
        super().__init__(client, entry, "scan_wifi")

    async def async_press(self) -> None:
        title, nid = "BGH Local: búsqueda de redes", "bgh_local_scan"
        async_create(self.hass, "Buscando redes… el resultado aparece acá en unos 10 segundos.", title=title, notification_id=nid)
        packets = await self._client.async_scan_wifi()
        async_create(self.hass, summarize_scan(packets), title=title, notification_id=nid)


class BghLocalAtReadButton(BghLocalEntity, ButtonEntity):
    """Prueba: lee red, señal, firmware y acceso web por el canal AT del módulo (solo lectura)."""

    _attr_name = "Leer datos del módulo WiFi (prueba)"
    _attr_icon = "mdi:information-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, client, entry: BghLocalConfigEntry) -> None:
        super().__init__(client, entry, "at_read")

    async def async_press(self) -> None:
        title, nid = "BGH Local: datos del módulo WiFi", "bgh_local_at"
        data = await async_at_read(self._client.host)
        if data is None:
            text = ("**El módulo no respondió al canal AT (UDP 48899).** "
                    "BGH lo desactivó o le cambió la contraseña: por esta vía no se pueden leer esos datos.")
        else:
            text = "\n".join(f"- **{k}:** {v}" for k, v in data.items())
        async_create(self.hass, text, title=title, notification_id=nid)
