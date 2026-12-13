"""Config flow.

- Al agregar la integración, busca aires BGH en la red (pedido de estado por broadcast)
  y los ofrece para elegir. Si no encuentra ninguno, se cargan IP y MAC a mano.
- Descubrimiento automático: Home Assistant avisa cuando ve en la red un equipo con MAC
  de módulo Hi-Flying (AC:CF:23); se confirma pidiéndole el estado antes de ofrecerlo.
- unique_id = MAC. Si el aire cambia de IP, la entrada se actualiza sola.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from . import client as bgh_client
from .const import CONF_HOST, CONF_MAC, CONF_NAME, DEFAULT_NAME, DOMAIN
from .protocol import mac_to_bytes

MANUAL = "manual"


def _norm_mac(mac: str) -> str:
    return mac_to_bytes(mac).hex(":")


class BghLocalConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._found: dict[str, str] = {}
        self._host: str | None = None
        self._mac: str | None = None

    async def _discover(self, target: str) -> dict[str, str]:
        try:
            return await bgh_client.async_discover(target)
        except OSError:
            return {}

    def _create(self, name: str, host: str, mac: str) -> ConfigFlowResult:
        return self.async_create_entry(title=name, data={CONF_NAME: name, CONF_HOST: host, CONF_MAC: mac})

    # --- agregado desde la interfaz, con búsqueda -----------------------------

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        configured = {e.unique_id for e in self._async_current_entries()}
        found = await self._discover(bgh_client.DISCOVERY_TARGET)
        self._found = {mac: ip for mac, ip in found.items() if mac not in configured}
        if not self._found:
            return await self.async_step_manual()
        return await self.async_step_pick()

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            if user_input["device"] == MANUAL:
                return await self.async_step_manual()
            mac = user_input["device"]
            await self.async_set_unique_id(mac)
            self._abort_if_unique_id_configured()
            return self._create(user_input[CONF_NAME], self._found[mac], mac)

        options = {mac: f"{mac.upper()} ({ip})" for mac, ip in self._found.items()}
        options[MANUAL] = "Cargar IP y MAC a mano"
        return self.async_show_form(
            step_id="pick",
            data_schema=vol.Schema({
                vol.Required("device", default=next(iter(self._found))): vol.In(options),
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
            }),
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                mac = _norm_mac(user_input[CONF_MAC])
            except ValueError:
                errors[CONF_MAC] = "invalid_mac"
            else:
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_configured(updates={CONF_HOST: user_input[CONF_HOST]})
                return self._create(user_input[CONF_NAME], user_input[CONF_HOST].strip(), mac)

        schema = vol.Schema({
            vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
            vol.Required(CONF_HOST): str,
            vol.Required(CONF_MAC): str,
        })
        return self.async_show_form(
            step_id="manual", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )

    # --- descubrimiento automático por DHCP ------------------------------------

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        mac = _norm_mac(discovery_info.macaddress)
        await self.async_set_unique_id(mac)
        self._abort_if_unique_id_configured(updates={CONF_HOST: discovery_info.ip})
        # AC:CF:23 lo usan muchos equipos con módulo Hi-Flying: confirmamos que sea un aire BGH.
        found = await self._discover(discovery_info.ip)
        if mac not in found:
            return self.async_abort(reason="not_bgh")
        self._host, self._mac = found[mac], mac
        self.context["title_placeholders"] = {"name": f"Aire BGH {mac[-8:].upper()}"}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self._create(user_input[CONF_NAME], self._host, self._mac)
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({vol.Required(CONF_NAME, default=DEFAULT_NAME): str}),
            description_placeholders={"host": self._host, "mac": self._mac.upper()},
        )
