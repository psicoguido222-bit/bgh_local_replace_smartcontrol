"""Sensor de temperatura ambiente (para gráficos y automatizaciones)."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BghLocalConfigEntry
from .entity import BghLocalEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: BghLocalConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([BghLocalRoomTemperature(entry.runtime_data, entry), BghLocalWifiSignal(entry.runtime_data, entry)])


class BghLocalRoomTemperature(BghLocalEntity, SensorEntity):
    _attr_name = "Temperatura ambiente"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1

    def __init__(self, client, entry: BghLocalConfigEntry) -> None:
        super().__init__(client, entry, "room_temperature")

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._client.add_listener(self._update))

    @callback
    def _update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self._client.is_fresh

    @property
    def native_value(self) -> float | None:
        st = self._client.last_status
        if st is None or not -10 <= st.current_temp <= 60:
            return None
        return st.current_temp


class BghLocalWifiSignal(BghLocalEntity, SensorEntity):
    """Señal WiFi del módulo y red a la que está conectado (canal AT, cada 5 minutos)."""

    _attr_name = "Señal WiFi"
    _attr_icon = "mdi:wifi"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, client, entry: BghLocalConfigEntry) -> None:
        super().__init__(client, entry, "wifi_signal")

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._client.add_listener(self._update))

    @callback
    def _update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self._client.wifi is not None

    @property
    def native_value(self) -> int | None:
        return self._client.wifi["senal"] if self._client.wifi else None

    @property
    def extra_state_attributes(self) -> dict:
        w = self._client.wifi or {}
        return {"red": w.get("red"), "router": w.get("ap"), "calidad": w.get("calidad"), "ultima_busqueda": w.get("leido")}
