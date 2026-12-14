"""Clase base: todas las entidades cuelgan de un único dispositivo, identificado por MAC."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity import Entity

from .client import BghLocalClient
from .const import CONF_MAC, CONF_NAME, DEFAULT_NAME, DOMAIN


class BghLocalEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, client: BghLocalClient, entry: ConfigEntry, key: str) -> None:
        self._client = client
        mac = entry.data[CONF_MAC].lower()
        self._attr_unique_id = f"{mac}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            manufacturer="BGH",
            model=f"Módulo WiFi {client.model}" if client.model else "Módulo WiFi",
            sw_version=client.firmware,
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
        )
