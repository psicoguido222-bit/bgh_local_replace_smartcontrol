"""BGH Local: integración local para aires BGH con módulo WiFi (protocolo HabeetatIP)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import voluptuous as vol
from homeassistant.components.persistent_notification import async_create
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .client import BghLocalClient
from .const import CONF_HOST, CONF_MAC, DOMAIN, POLL_INTERVAL, UDP_PORT_STATUS, WIFI_READ_INTERVAL
from .protocol import describe_response

PLATFORMS: list[Platform] = [Platform.CLIMATE, Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type BghLocalConfigEntry = ConfigEntry[BghLocalClient]

SERVICE_SEND_COMMAND = "enviar_comando"
SEND_COMMAND_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Required("command_id"): cv.string,
        vol.Optional("payload", default=""): cv.string,
        vol.Optional("espera", default=3): vol.All(vol.Coerce(float), vol.Range(min=0.5, max=15)),
    }
)


CARD_URL = "/bgh_local/bgh-climate-card.js"
CARD_FILE = Path(__file__).parent / "frontend" / "bgh-climate-card.js"


async def _async_register_card(hass: HomeAssistant) -> None:
    """Sirve la tarjeta desde la integración y la carga en el frontend.
    Así no hace falta copiarla a www ni agregarla como recurso."""
    if hass.http is None:
        return
    from homeassistant.components.http import StaticPathConfig

    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(CARD_FILE), False)])
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url

        version = await hass.async_add_executor_job(lambda: str(int(CARD_FILE.stat().st_mtime)))
        add_extra_js_url(hass, f"{CARD_URL}?v={version}")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Tarjeta incluida y servicio de diagnóstico (por ejemplo para el IR crudo 0x30)."""
    await _async_register_card(hass)

    async def send_command(call: ServiceCall) -> ServiceResponse:
        entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
        if entry_id := call.data.get("config_entry_id"):
            entries = [e for e in entries if e.entry_id == entry_id]
        if not entries:
            raise ServiceValidationError("No hay ningún aire BGH Local cargado")
        try:
            command_id = int(call.data["command_id"].strip().removeprefix("0x"), 16)
            payload = bytes.fromhex(call.data["payload"].replace(" ", ""))
            if not 0 <= command_id <= 0xFF:
                raise ValueError
        except ValueError as err:
            raise ServiceValidationError("command_id y payload van en hexadecimal (ej.: 30 y b5f5a5)") from err

        client: BghLocalClient = entries[0].runtime_data
        responses = await client.async_send_raw(command_id, payload, call.data["espera"])
        lines = [describe_response(r) for r in responses]
        text = f"Enviado: comando `{command_id:02x}` con `{payload.hex() or '(vacío)'}`\n\n"
        text += "\n".join(f"- `{line}`" for line in lines) if lines else "Sin respuesta del módulo (aparte del estado)."
        async_create(hass, text, title="BGH Local: comando de prueba", notification_id="bgh_local_cmd")
        return {"respuestas": [r.hex() for r in responses], "detalle": lines}

    hass.services.async_register(
        DOMAIN, SERVICE_SEND_COMMAND, send_command, schema=SEND_COMMAND_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BghLocalConfigEntry) -> bool:
    client = BghLocalClient(entry.data[CONF_HOST], entry.data[CONF_MAC])
    try:
        await client.async_start()
    except OSError as err:
        raise ConfigEntryNotReady(
            f"No se pudo abrir el puerto UDP {UDP_PORT_STATUS}: otra app lo usa en exclusiva ({err})"
        ) from err

    entry.runtime_data = client
    entry.async_on_unload(client.async_stop)

    async def _poll(_now=None) -> None:
        client.check_stale()
        await client.async_poll()

    entry.async_on_unload(async_track_time_interval(hass, _poll, timedelta(seconds=POLL_INTERVAL)))
    await _poll()
    await client.async_read_version()   # modelo y firmware para la ficha del dispositivo

    async def _read_wifi(_now=None) -> None:
        await client.async_read_wifi()

    entry.async_on_unload(async_track_time_interval(hass, _read_wifi, timedelta(seconds=WIFI_READ_INTERVAL)))
    entry.async_create_background_task(hass, _read_wifi(), "bgh_local_wifi")

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BghLocalConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
