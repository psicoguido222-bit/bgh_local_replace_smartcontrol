"""Entidad climate: modo, ventilador, temperatura 17–30 °C, swing y turbo (preset boost).

Modo, ventilador y temperaturas vienen del aire. Swing y turbo NO los informa el aire:
se asumen según lo que manda Home Assistant y se corrigen con los códigos del control
remoto que publica el módulo (IR-CMD). Se restauran al reiniciar.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    PRESET_BOOST,
    PRESET_NONE,
    SWING_OFF,
    SWING_ON,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.restore_state import RestoreEntity

from . import BghLocalConfigEntry
from .const import (
    HVAC_TOGGLE_SWING,
    HVAC_TOGGLE_TURBO,
    MAX_TEMP,
    MIN_TEMP,
    MODULE_FAN_AUTO,
    MODULE_FAN_HIGH,
    MODULE_FAN_LOW,
    MODULE_FAN_MEDIUM,
    MODULE_MODE_AUTO,
    MODULE_MODE_COOL,
    MODULE_MODE_DRY,
    MODULE_MODE_FAN,
    MODULE_MODE_HEAT,
    MODULE_MODE_OFF,
)
from .entity import BghLocalEntity
from .protocol import Status

HA_TO_MODULE_MODE = {
    HVACMode.OFF: MODULE_MODE_OFF,
    HVACMode.COOL: MODULE_MODE_COOL,
    HVACMode.HEAT: MODULE_MODE_HEAT,
    HVACMode.DRY: MODULE_MODE_DRY,
    HVACMode.FAN_ONLY: MODULE_MODE_FAN,
    HVACMode.AUTO: MODULE_MODE_AUTO,
}
MODULE_TO_HA_MODE = {v: k for k, v in HA_TO_MODULE_MODE.items()}

HA_TO_MODULE_FAN = {
    FAN_LOW: MODULE_FAN_LOW,
    FAN_MEDIUM: MODULE_FAN_MEDIUM,
    FAN_HIGH: MODULE_FAN_HIGH,
    FAN_AUTO: MODULE_FAN_AUTO,
}
MODULE_TO_HA_FAN = {v: k for k, v in HA_TO_MODULE_FAN.items()}

TURBO_MODES = {HVACMode.COOL}  # la app solo ofrece turbo en frío (getModesAllowingTurbo = [1])


async def async_setup_entry(
    hass: HomeAssistant, entry: BghLocalConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([BghLocalClimate(entry.runtime_data, entry)])


class BghLocalClimate(BghLocalEntity, ClimateEntity, RestoreEntity):
    _attr_name = None  # toma el nombre del dispositivo
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = MIN_TEMP
    _attr_max_temp = MAX_TEMP
    _attr_target_temperature_step = 1
    _attr_hvac_modes = list(HA_TO_MODULE_MODE)
    _attr_fan_modes = list(HA_TO_MODULE_FAN)
    _attr_swing_modes = [SWING_OFF, SWING_ON]
    _attr_preset_modes = [PRESET_NONE, PRESET_BOOST]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, client, entry: BghLocalConfigEntry) -> None:
        super().__init__(client, entry, "climate")
        self._attr_hvac_mode = HVACMode.OFF
        self._attr_fan_mode = FAN_AUTO
        self._attr_target_temperature = 24.0
        self._attr_current_temperature = None
        self._last_on_mode: HVACMode = HVACMode.COOL
        self._was_available = False

    # --- ciclo de vida ------------------------------------------------------

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._client.set_extra("swing", last.attributes.get("swing_mode") == SWING_ON, notify=False)
            self._client.set_extra("turbo", last.attributes.get("preset_mode") == PRESET_BOOST, notify=False)
            if last.attributes.get("last_on_mode") in (m.value for m in HVACMode if m != HVACMode.OFF):
                self._last_on_mode = HVACMode(last.attributes["last_on_mode"])
        self.async_on_remove(self._client.add_listener(self._handle_update))
        self.async_on_remove(
            async_track_time_interval(self.hass, self._check_available, timedelta(seconds=15))
        )
        if self._client.last_status is not None:
            self._apply_status(self._client.last_status)
        self._was_available = self.available

    @property
    def swing_mode(self) -> str:
        return SWING_ON if self._client.extras["swing"] else SWING_OFF

    @property
    def preset_mode(self) -> str:
        return PRESET_BOOST if self._client.extras["turbo"] else PRESET_NONE

    @property
    def available(self) -> bool:
        return self._client.is_fresh

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        st = self._client.last_status
        return {
            "last_on_mode": self._last_on_mode,
            "module_flags": st.flags if st else None,
            "module_ip": self._client.host,
        }

    @callback
    def _check_available(self, _now=None) -> None:
        if self.available != self._was_available:
            self._was_available = self.available
            self.async_write_ha_state()

    # --- estado que llega del aire -----------------------------------------

    @callback
    def _handle_update(self) -> None:
        if self._client.last_status is not None:
            self._apply_status(self._client.last_status)
        self._was_available = self.available
        self.async_write_ha_state()

    def _apply_status(self, status: Status) -> None:
        if (mode := MODULE_TO_HA_MODE.get(status.mode)) is not None:
            self._set_local_mode(mode)
        if (fan := MODULE_TO_HA_FAN.get(status.fan)) is not None:
            self._attr_fan_mode = fan
        if -10 <= status.current_temp <= 60:
            self._attr_current_temperature = status.current_temp
        if 10 <= status.target_temp <= 35:
            self._attr_target_temperature = status.target_temp

    def _set_local_mode(self, mode: HVACMode) -> None:
        self._attr_hvac_mode = mode
        if mode != HVACMode.OFF:
            self._last_on_mode = mode
        if mode not in TURBO_MODES:
            self._client.set_extra("turbo", False, notify=False)  # turbo solo existe en frío

    # --- comandos -----------------------------------------------------------

    async def _send(self, mode: HVACMode) -> None:
        await self._client.async_set_mode(
            HA_TO_MODULE_MODE[mode], HA_TO_MODULE_FAN[self._attr_fan_mode], self._attr_target_temperature
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self._send(hvac_mode)
        self._set_local_mode(hvac_mode)
        self.async_write_ha_state()

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(self._last_on_mode)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            self._attr_target_temperature = float(min(max(round(temp), MIN_TEMP), MAX_TEMP))
        mode = kwargs.get(ATTR_HVAC_MODE, self._attr_hvac_mode)
        # Apagado: solo se guarda el objetivo, no se enciende el aire.
        if mode != HVACMode.OFF:
            await self._send(mode)
            self._set_local_mode(mode)
        self.async_write_ha_state()

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        self._attr_fan_mode = fan_mode
        if self._attr_hvac_mode != HVACMode.OFF:
            await self._send(self._attr_hvac_mode)
        self.async_write_ha_state()

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        if swing_mode != self.swing_mode:
            await self._client.async_toggle(HVAC_TOGGLE_SWING)
            self._client.set_extra("swing", swing_mode == SWING_ON)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode == self.preset_mode:
            return
        if self._attr_hvac_mode not in TURBO_MODES:
            if preset_mode == PRESET_BOOST:
                raise HomeAssistantError("El turbo solo funciona en modo frío")
            self._client.set_extra("turbo", False)  # corrige un estado viejo, sin mandar nada
        else:
            await self._client.async_toggle(HVAC_TOGGLE_TURBO)
            self._client.set_extra("turbo", preset_mode == PRESET_BOOST)
