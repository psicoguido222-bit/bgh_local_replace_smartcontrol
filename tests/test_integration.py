"""Prueba de punta a punta: Home Assistant real + un aire simulado por UDP en 127.0.0.1.

El aire simulado responde como el tuyo: reporte de 29 bytes por 20911 ante el pedido de estado,
y aplica los comandos 0x61 (modo/vent./temp.) y 0x62 (swing/turbo).
Ejecutar:  pytest tests/test_integration.py -v
"""
import asyncio
import socket

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.bgh_local.const import DOMAIN

MAC = bytes.fromhex("accf23123456")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield
HOST = "127.0.0.1"


class FakeAC(asyncio.DatagramProtocol):
    def __init__(self, mac=MAC):
        self.mac = mac
        self.mode, self.fan, self.flags, self.cur, self.target = 1, 3, 0, 28.0, 25.0
        self.toggles: list[int] = []
        self.set_modes: list[bytes] = []
        self.out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def status(self, mac=None) -> bytes:
        t = lambda v: int(round(v * 100)).to_bytes(2, "little", signed=True)
        return (b"\x00" + (mac or self.mac) + b"\xff" * 6 + bytes([0x42, 0x01, 0x00, 0xFD, 0x06])
                + bytes([self.mode, self.fan, self.flags]) + t(self.cur) + t(self.target) + bytes(4))

    def push(self, data: bytes) -> None:
        self.out.sendto(data, (HOST, 20911))

    def datagram_received(self, data, addr):
        cmd = data[16]
        if cmd == 0xE4:
            self.push(self.status())
        elif cmd == 0x61 and data[7:13] == self.mac:
            self.set_modes.append(data)
            self.mode, self.fan, self.flags = data[17], data[18], data[19]
            self.target = int.from_bytes(data[20:22], "little") / 100
            self.push(self.status()[:22])  # ACK de 22 bytes, que hay que ignorar
        elif cmd == 0x62 and data[7:13] == self.mac:
            self.toggles.append(data[17])


@pytest.fixture
async def fake_ac(socket_enabled):
    loop = asyncio.get_running_loop()
    ac = FakeAC()
    transport, _ = await loop.create_datagram_endpoint(lambda: ac, local_addr=(HOST, 20910))
    yield ac
    transport.close()
    ac.out.close()


async def _setup(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] == "form"
    bad = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Aire BGH", "host": HOST, "mac": "AC:CF:23:XX"})
    assert bad["errors"] == {"mac": "invalid_mac"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Aire BGH", "host": HOST, "mac": "AC-CF-23-12-34-56"})
    assert result["type"] == "create_entry"
    assert result["data"]["mac"] == "ac:cf:23:12:34:56"
    await hass.async_block_till_done()
    await asyncio.sleep(0.3)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    ent = er.async_get(hass).async_get_entity_id("climate", DOMAIN, "ac:cf:23:12:34:56_climate")
    return entry, ent


async def _call(hass, service, eid, **data):
    await hass.services.async_call("climate", service, {"entity_id": eid, **data}, blocking=True)
    await asyncio.sleep(0.2)
    await hass.async_block_till_done()


async def test_full_flow(hass, fake_ac):
    entry, eid = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    st = hass.states.get(eid)
    assert st.state == "cool", st
    assert st.attributes["fan_mode"] == "high"
    assert st.attributes["current_temperature"] == 28.0
    assert st.attributes["temperature"] == 25.0
    assert st.attributes["min_temp"] == 17 and st.attributes["max_temp"] == 30
    assert st.attributes["swing_modes"] == ["off", "on"]
    assert st.attributes["preset_modes"] == ["none", "boost"]
    assert st.attributes["fan_modes"] == ["low", "medium", "high", "auto"]

    await _call(hass, "set_hvac_mode", eid, hvac_mode="heat")
    assert fake_ac.set_modes[-1][17:22] == bytes([2, 3, 0]) + (2500).to_bytes(2, "little")
    assert hass.states.get(eid).state == "heat"

    await _call(hass, "set_temperature", eid, temperature=22)
    assert fake_ac.target == 22.0 and hass.states.get(eid).attributes["temperature"] == 22.0

    await _call(hass, "set_fan_mode", eid, fan_mode="auto")
    assert fake_ac.fan == 0xFE and hass.states.get(eid).attributes["fan_mode"] == "auto"

    # Turbo: solo en frío
    with pytest.raises(HomeAssistantError):
        await _call(hass, "set_preset_mode", eid, preset_mode="boost")
    assert fake_ac.toggles == []
    await _call(hass, "set_hvac_mode", eid, hvac_mode="cool")
    await _call(hass, "set_preset_mode", eid, preset_mode="boost")
    assert fake_ac.toggles == [0x71] and hass.states.get(eid).attributes["preset_mode"] == "boost"
    await _call(hass, "set_hvac_mode", eid, hvac_mode="fan_only")
    assert hass.states.get(eid).attributes["preset_mode"] == "none"

    # Swing: un toggle por cambio real
    await _call(hass, "set_swing_mode", eid, swing_mode="on")
    await _call(hass, "set_swing_mode", eid, swing_mode="on")
    assert fake_ac.toggles == [0x71, 0x51]
    assert hass.states.get(eid).attributes["swing_mode"] == "on"

    # Apagar y prender vuelve al último modo
    await _call(hass, "turn_off", eid)
    assert fake_ac.mode == 0 and hass.states.get(eid).state == "off"
    await _call(hass, "set_temperature", eid, temperature=26)  # apagado: no enciende
    assert fake_ac.mode == 0
    await _call(hass, "turn_on", eid)
    assert fake_ac.mode == 4 and fake_ac.target == 26.0 and hass.states.get(eid).state == "fan_only"

    # Paquetes ajenos no cambian nada: otra MAC, ACK, texto IR-CMD
    fake_ac.push(fake_ac.status(mac=bytes.fromhex("accf23000000"))[:16] + b"\xfd\x06" + bytes([2, 1, 0]) + bytes(8))
    fake_ac.push(b"\x00\x00\xf5>> COOL 25, b2 4d 3f c0")
    other = FakeAC(mac=bytes.fromhex("accf23111111")); other.mode = 2
    fake_ac.push(other.status()); other.out.close()
    await asyncio.sleep(0.2); await hass.async_block_till_done()
    assert hass.states.get(eid).state == "fan_only"

    # Cambio desde el control remoto: llega por broadcast
    fake_ac.mode, fake_ac.cur = 1, 23.5
    fake_ac.push(fake_ac.status())
    await asyncio.sleep(0.2); await hass.async_block_till_done()
    st = hass.states.get(eid)
    assert st.state == "cool" and st.attributes["current_temperature"] == 23.5

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_flags_from_status_are_echoed(hass, fake_ac):
    fake_ac.flags = 0x08
    _, eid = await _setup(hass)
    await _call(hass, "set_temperature", eid, temperature=24)
    assert fake_ac.set_modes[-1][19] == 0x08


async def test_port_busy_retries(hass, socket_enabled):
    busy = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    busy.bind(("0.0.0.0", 20911))
    try:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Aire BGH", "host": HOST, "mac": "accf23123456"})
        await hass.async_block_till_done()
        entry = hass.config_entries.async_entries(DOMAIN)[0]
        assert entry.state is ConfigEntryState.SETUP_RETRY
    finally:
        busy.close()


async def test_unavailable_without_status(hass, socket_enabled):
    # Sin aire que responda: la entidad queda no disponible
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Aire BGH", "host": HOST, "mac": "accf23123456"})
    await hass.async_block_till_done()
    eid = er.async_get(hass).async_get_entity_id("climate", DOMAIN, "ac:cf:23:12:34:56_climate")
    assert hass.states.get(eid).state == "unavailable"
