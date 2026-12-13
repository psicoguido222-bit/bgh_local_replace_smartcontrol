"""BGH Local: integración local para aires BGH con módulo WiFi (protocolo HabeetatIP)."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.event import async_track_time_interval

from .client import BghLocalClient
from .const import CONF_HOST, CONF_MAC, POLL_INTERVAL, UDP_PORT_STATUS

PLATFORMS: list[Platform] = [Platform.CLIMATE, Platform.BUTTON]

type BghLocalConfigEntry = ConfigEntry[BghLocalClient]


async def async_setup_entry(hass: HomeAssistant, entry: BghLocalConfigEntry) -> bool:
    client = BghLocalClient(entry.data[CONF_HOST], entry.data[CONF_MAC])
    try:
        await client.async_start()
    except OSError as err:
        raise ConfigEntryNotReady(
            f"No se pudo abrir el puerto UDP {UDP_PORT_STATUS}. "
            f"¿Sigue instalada bgh_smart o abierta otra app que lo use? ({err})"
        ) from err

    entry.runtime_data = client
    entry.async_on_unload(client.async_stop)

    async def _poll(_now=None) -> None:
        await client.async_poll()

    entry.async_on_unload(async_track_time_interval(hass, _poll, timedelta(seconds=POLL_INTERVAL)))
    await _poll()  # primer estado sin esperar 20 s

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BghLocalConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
