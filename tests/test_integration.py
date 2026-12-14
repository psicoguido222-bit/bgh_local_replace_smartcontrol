"""Pruebas de punta a punta: Home Assistant real + un aire simulado por UDP en 127.0.0.1.

El aire simulado se comporta como el real: responde el pedido de estado con el reporte de
29 bytes por 20911, aplica 0x61 y 0x62, y publica los códigos del control remoto (IR-CMD).
Ejecutar:  pytest -v
"""
import asyncio
import socket

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from custom_components.bgh_local import client as bgh_client
from custom_components.bgh_local.const import DOMAIN

MAC = bytes.fromhex("accf23123456")
MAC_TXT = "ac:cf:23:12:34:56"
HOST = "127.0.0.1"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def fast_discovery(monkeypatch):
    monkeypatch.setattr(bgh_client, "DISCOVERY_TARGET", HOST)
    monkeypatch.setattr(bgh_client, "DISCOVERY_TIMEOUT", 0.5)
    monkeypatch.setattr(bgh_client, "ECHO_WINDOW", 1.0)


class FakeAC(asyncio.DatagramProtocol):
    def __init__(self, mac=MAC):
        self.mac = mac
        self.mode, self.fan, self.flags, self.cur, self.target = 1, 3, 0, 28.0, 25.0
        self.toggles: list[int] = []
        self.set_modes: list[bytes] = []
        self.raw: list[bytes] = []
        self.echo = True          # publica ">> ..." al ejecutar un toggle, como el módulo
        self.last_seq = None      # como el real: ignora un paquete con la misma secuencia que el anterior
        self.polls_answered = 0
        self.seq = 0x40
        self.out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def header(self, cmd: int) -> bytes:
        self.seq = (self.seq + 1) % 256
        return b"\x00" + self.mac + b"\xff" * 6 + bytes([self.seq, 0x01, 0x00, cmd])

    def status(self) -> bytes:
        t = lambda v: int(round(v * 100)).to_bytes(2, "little", signed=True)
        return (self.header(0xFD) + bytes([0x06, self.mode, self.fan, self.flags])
                + t(self.cur) + t(self.target) + bytes(4))

    def ir(self, text: str) -> bytes:
        return self.header(0xF5) + text.encode("latin-1")

    def connection_made(self, transport):
        self.transport = transport

    def push(self, data: bytes) -> None:
        self.out.sendto(data, (HOST, 20911))

    def datagram_received(self, data, addr):
        cmd = data[16]
        if data[13] == self.last_seq:
            return
        self.last_seq = data[13]
        if cmd == 0xE4:
            self.polls_answered += 1
            self.push(self.status())
        elif data[7:13] != self.mac:
            return
        elif cmd == 0x61:
            self.set_modes.append(data)
            self.mode, self.fan, self.flags = data[17], data[18], data[19]
            self.target = int.from_bytes(data[20:22], "little") / 100
            self.push(self.status()[:22])  # ACK de 22 bytes, a ignorar
        elif cmd == 0xE1:
            self.transport.sendto(self.header(0xF1)[:7] + bytes(6) + self.header(0xF1)[13:] + b"BGH-7032,1.0.0.0", addr)
        elif cmd == 0x62:
            self.toggles.append(data[17])
            if self.echo:
                code = {0x51: "b2 4d 6b 94 e0 1f", 0x71: "b5 4a f5 0a a2 5d"}[data[17]]
                self.push(self.ir(f">> CMD, {code}"))
        else:
            self.raw.append(data)
            # 0x30 con 3 bytes -> "parámetro incorrecto"; otro -> "comando incorrecto"
            self.transport.sendto(self.header(0xF4) + bytes([0x07 if cmd == 0x30 else 0x04]), addr)


@pytest.fixture
async def fake_ac(socket_enabled):
    loop = asyncio.get_running_loop()
    ac = FakeAC()
    transport, _ = await loop.create_datagram_endpoint(lambda: ac, local_addr=(HOST, 20910))
    yield ac
    transport.close()
    ac.out.close()


async def settle(hass, t=0.25):
    await asyncio.sleep(t)
    await hass.async_block_till_done()


async def _setup(hass):
    """Agregar desde la interfaz: encuentra el aire solo y se elige de la lista."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["step_id"] == "pick", result
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"device": MAC_TXT, "name": "Aire BGH"})
    assert result["type"] == "create_entry"
    assert result["data"] == {"name": "Aire BGH", "host": HOST, "mac": MAC_TXT}
    await settle(hass, 0.3)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    reg = er.async_get(hass)
    ids = {key: reg.async_get_entity_id(dom, DOMAIN, f"{MAC_TXT}_{key}") for dom, key in (
        ("climate", "climate"), ("sensor", "room_temperature"), ("binary_sensor", "eco"),
        ("binary_sensor", "sleep"), ("binary_sensor", "led"), ("button", "swing_toggle"),
        ("button", "turbo_toggle"), ("button", "scan_wifi"), ("button", "at_read"))}
    assert all(ids.values()), ids
    return entry, ids


async def _call(hass, service, eid, **data):
    await hass.services.async_call("climate", service, {"entity_id": eid, **data}, blocking=True)
    await settle(hass)


async def test_full_flow(hass, fake_ac):
    entry, ids = await _setup(hass)
    eid = ids["climate"]
    assert entry.state is ConfigEntryState.LOADED
    st = hass.states.get(eid)
    assert st.state == "cool"
    assert st.attributes["fan_mode"] == "high"
    assert st.attributes["current_temperature"] == 28.0
    assert st.attributes["temperature"] == 25.0
    assert (st.attributes["min_temp"], st.attributes["max_temp"]) == (17, 30)
    assert st.attributes["swing_modes"] == ["off", "on"]
    assert st.attributes["preset_modes"] == ["none", "boost"]
    assert st.attributes["fan_modes"] == ["low", "medium", "high", "auto"]
    assert hass.states.get(ids["room_temperature"]).state == "28.0"
    assert hass.states.get(ids["led"]).state == "on"
    from homeassistant.helpers import device_registry as dr
    dev = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, MAC_TXT)})
    assert dev.model == "Módulo WiFi BGH-7032" and dev.sw_version == "1.0.0.0"
    assert hass.states.get(ids["eco"]).state == "off"

    await _call(hass, "set_hvac_mode", eid, hvac_mode="heat")
    assert fake_ac.set_modes[-1][17:22] == bytes([2, 3, 0]) + (2500).to_bytes(2, "little")
    assert hass.states.get(eid).state == "heat"

    await _call(hass, "set_temperature", eid, temperature=22)
    assert fake_ac.target == 22.0 and hass.states.get(eid).attributes["temperature"] == 22.0

    await _call(hass, "set_fan_mode", eid, fan_mode="auto")
    assert fake_ac.fan == 0xFE and hass.states.get(eid).attributes["fan_mode"] == "auto"

    with pytest.raises(HomeAssistantError):
        await _call(hass, "set_preset_mode", eid, preset_mode="boost")
    assert fake_ac.toggles == []
    await _call(hass, "set_hvac_mode", eid, hvac_mode="cool")
    await _call(hass, "set_preset_mode", eid, preset_mode="boost")
    assert fake_ac.toggles == [0x71] and hass.states.get(eid).attributes["preset_mode"] == "boost"
    await _call(hass, "set_hvac_mode", eid, hvac_mode="fan_only")
    assert hass.states.get(eid).attributes["preset_mode"] == "none"

    # Swing desde HA: el módulo publica un eco ">>" que NO debe volver a alternarlo
    await _call(hass, "set_swing_mode", eid, swing_mode="on")
    await _call(hass, "set_swing_mode", eid, swing_mode="on")
    assert fake_ac.toggles == [0x71, 0x51]
    await settle(hass)
    assert hass.states.get(eid).attributes["swing_mode"] == "on"

    await _call(hass, "turn_off", eid)
    assert fake_ac.mode == 0 and hass.states.get(eid).state == "off"
    await _call(hass, "set_temperature", eid, temperature=26)   # apagado: no enciende
    assert fake_ac.mode == 0
    await _call(hass, "turn_on", eid)
    assert fake_ac.mode == 4 and fake_ac.target == 26.0 and hass.states.get(eid).state == "fan_only"

    # Paquetes ajenos: otro aire, texto sin MAC conocida, ACK
    other = FakeAC(mac=bytes.fromhex("accf23999999")); other.mode = 2
    fake_ac.push(other.status()); fake_ac.push(other.ir("IR-CMD <6>  b2 4d 6b 94 e0 1f")); other.out.close()
    await settle(hass)
    assert hass.states.get(eid).state == "fan_only"
    assert hass.states.get(eid).attributes["swing_mode"] == "on"

    # Cambio de modo con el control remoto: llega el estado por broadcast
    fake_ac.mode, fake_ac.cur = 1, 23.5
    fake_ac.push(fake_ac.status())
    await settle(hass)
    assert hass.states.get(eid).state == "cool"
    assert hass.states.get(ids["room_temperature"]).state == "23.5"

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_remote_control_keeps_ha_in_sync(hass, fake_ac):
    """El desfase: funciones que el aire no informa, cambiadas con el control remoto."""
    _, ids = await _setup(hass)
    eid = ids["climate"]

    def a(key="climate", attr=None):
        st = hass.states.get(ids[key])
        return st.attributes[attr] if attr else st.state

    await asyncio.sleep(1.1)  # fuera de la ventana de eco
    fake_ac.push(fake_ac.ir("IR-CMD <6>  b2 4d 6b 94 e0 1f"))           # swing
    await settle(hass)
    assert a(attr="swing_mode") == "on"
    fake_ac.push(fake_ac.ir("IR-CMD <6>  b2 4d 6b 94 e0 1f"))           # repetido = mismo mensaje
    fake_ac.push(fake_ac.ir("IR-CMD <6>  b2 4d 6b 94 e0 1f"))           # (otra secuencia: es otro apretón)
    await settle(hass)
    assert a(attr="swing_mode") == "on"   # dos apretones más: on -> off -> on

    fake_ac.push(fake_ac.ir("IR-CMD <6>  b5 4a f5 0a a2 5d"))           # turbo en frío
    await settle(hass)
    assert a(attr="preset_mode") == "boost"

    fake_ac.push(fake_ac.ir("IR-CMD <8>  b5 4a f5 0a 82 7d 40 bf"))     # eco on
    await settle(hass)
    assert a("eco") == "on"
    fake_ac.push(fake_ac.ir("IR-CMD <12>  b5 4a f5 0a a5 5a b5 4a f5 0a a5 5a"))   # display
    await settle(hass)
    assert a("led") == "off"
    fake_ac.push(fake_ac.ir("IR-CMD <18>  b2 4d e0 1f 03 fc  b2 4d bf 40 40 bf  b2 4d bf 40 40 bf"))
    await settle(hass)
    assert a("sleep") == "on"
    fake_ac.push(fake_ac.ir("IR-CMD <12>  b2 4d bf 40 40 bf b2 4d bf 40 40 bf"))   # sleep off
    await settle(hass)
    assert a("sleep") == "off"
    fake_ac.push(fake_ac.ir("IR-CMD <8>  b5 4a f5 0a 83 7c 40 bf"))     # eco off
    await settle(hass)
    assert a("eco") == "off"

    # Mensaje duplicado (mismo paquete, misma secuencia): cuenta una sola vez
    dup = fake_ac.ir("IR-CMD <6>  b2 4d 6b 94 e0 1f")
    fake_ac.push(dup); fake_ac.push(dup)
    await settle(hass)
    assert a(attr="swing_mode") == "off"

    # Botón de resincronización: manda el toggle sin tocar el estado
    await hass.services.async_call("button", "press", {"entity_id": ids["swing_toggle"]}, blocking=True)
    await settle(hass)
    assert fake_ac.toggles == [0x51] and a(attr="swing_mode") == "off"


async def test_diagnostic_service(hass, fake_ac):
    await _setup(hass)
    resp = await hass.services.async_call(
        DOMAIN, "enviar_comando", {"command_id": "30", "payload": "b5 f5 a5", "espera": 0.6},
        blocking=True, return_response=True)
    assert fake_ac.raw[-1][16] == 0x30 and fake_ac.raw[-1][17:] == bytes.fromhex("b5f5a5")
    assert any("parámetro incorrecto" in d for d in resp["detalle"]), resp
    # Un comando que el módulo no conoce responde "comando incorrecto"
    resp = await hass.services.async_call(
        DOMAIN, "enviar_comando", {"command_id": "0x33", "espera": 0.6}, blocking=True, return_response=True)
    assert any("comando incorrecto" in d for d in resp["detalle"]), resp
    with pytest.raises(Exception):
        await hass.services.async_call(DOMAIN, "enviar_comando", {"command_id": "zz"}, blocking=True)


async def test_manual_when_nothing_found(hass, socket_enabled):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["step_id"] == "manual"
    bad = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Aire BGH", "host": HOST, "mac": "AC:CF:23:XX"})
    assert bad["errors"] == {"mac": "invalid_mac"}
    ok = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Aire BGH", "host": HOST, "mac": "AC-CF-23-12-34-56"})
    assert ok["type"] == "create_entry" and ok["data"]["mac"] == MAC_TXT
    await hass.async_block_till_done()
    eid = er.async_get(hass).async_get_entity_id("climate", DOMAIN, f"{MAC_TXT}_climate")
    assert hass.states.get(eid).state == "unavailable"   # nadie responde


async def test_dhcp_discovery(hass, fake_ac):
    info = DhcpServiceInfo(ip=HOST, hostname="hf-lpb100", macaddress="accf23123456")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=info)
    assert result["step_id"] == "confirm", result
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"name": "Living"})
    assert result["type"] == "create_entry" and result["data"]["host"] == HOST
    await settle(hass)
    # Otro equipo Hi-Flying que no es un aire BGH: se descarta
    info2 = DhcpServiceInfo(ip=HOST, hostname="x", macaddress="accf23000001")
    r2 = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=info2)
    assert r2["type"] == "abort" and r2["reason"] == "not_bgh"


async def test_flags_from_status_are_echoed(hass, fake_ac):
    fake_ac.flags = 0x08
    _, ids = await _setup(hass)
    await _call(hass, "set_temperature", ids["climate"], temperature=24)
    assert fake_ac.set_modes[-1][19] == 0x08


async def test_port_busy_retries(hass, socket_enabled):
    busy = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    busy.bind(("0.0.0.0", 20911))   # sin SO_REUSEADDR: uso exclusivo
    try:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Aire BGH", "host": HOST, "mac": "accf23123456"})
        await hass.async_block_till_done()
        assert hass.config_entries.async_entries(DOMAIN)[0].state is ConfigEntryState.SETUP_RETRY
    finally:
        busy.close()


async def test_card_is_served(hass, hass_client, socket_enabled):
    """La tarjeta viene con la integración: se sirve en /bgh_local/bgh-climate-card.js."""
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    resp = await client.get("/bgh_local/bgh-climate-card.js")
    assert resp.status == 200
    body = await resp.text()
    assert 'customElements.define("bgh-climate-card"' in body and '"2.4.0"' in body


async def test_card_is_auto_loaded(hass, socket_enabled):
    """Con el frontend cargado, la tarjeta se agrega sola (sin recurso manual)."""
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager
    from homeassistant.setup import async_setup_component

    from custom_components.bgh_local import _async_register_card

    assert await async_setup_component(hass, "http", {})
    urls: list[str] = []
    hass.data[DATA_EXTRA_MODULE_URL] = UrlManager(lambda *a: None, urls)
    hass.config.components.add("frontend")
    await _async_register_card(hass)
    assert any(u.startswith("/bgh_local/bgh-climate-card.js?v=") for u in hass.data[DATA_EXTRA_MODULE_URL].urls)



async def test_repeated_polls_are_answered(hass, fake_ac):
    """El módulo ignora una secuencia repetida: cada pedido de estado lleva una nueva.
    (Con la secuencia fija, el aire quedaba 'no disponible' de a ratos.)"""
    entry, ids = await _setup(hass)
    client = entry.runtime_data
    before = fake_ac.polls_answered
    for _ in range(4):
        await client.async_poll()
        await settle(hass, 0.15)
    assert fake_ac.polls_answered - before == 4
    assert hass.states.get(ids["climate"]).state == "cool"


async def test_unavailable_then_back(hass, fake_ac, monkeypatch):
    """Sin noticias del aire pasa a no disponible, y vuelve con el primer paquete."""
    from custom_components.bgh_local import client as cl
    entry, ids = await _setup(hass)
    c = entry.runtime_data
    fake_ac.datagram_received = lambda *a: None   # el aire deja de contestar
    c.last_seen -= 1000
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    from datetime import timedelta
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=40))
    await hass.async_block_till_done()
    assert hass.states.get(ids["climate"]).state == "unavailable"
    assert hass.states.get(ids["room_temperature"]).state == "unavailable"
    fake_ac.push(fake_ac.status())
    await settle(hass)
    assert hass.states.get(ids["climate"]).state == "cool"


class FakeHF(asyncio.DatagramProtocol):
    """Canal AT de un módulo Hi-Flying, con respuestas como las del manual."""
    REPLIES = {b"AT+WSLK\r": b"+ok=Wendy(AA:BB:CC:DD:EE:FF)\r\n\r\n", b"AT+WSLQ\r": b"+ok=Normal, 76%\r\n\r\n",
               b"AT+WEBU\r": b"+ok=admin,clave123\r\n\r\n", b"AT+VER\r": b"+ok=1.0.04a\r\n\r\n"}

    def __init__(self):
        self.received: list[bytes] = []

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        self.received.append(data)
        if data == b"HF-A11ASSISTHREAD":
            self.transport.sendto(b"127.0.0.1,ACCF23123456,HF-LPB100", addr)
        elif data in self.REPLIES:
            self.transport.sendto(self.REPLIES[data], addr)


async def test_at_read_is_read_only(socket_enabled):
    from custom_components.bgh_local.client import async_at_read
    loop = asyncio.get_running_loop()
    hf = FakeHF()
    transport, _ = await loop.create_datagram_endpoint(lambda: hf, local_addr=(HOST, 48899))
    try:
        data = await async_at_read(HOST, timeout=0.5)
    finally:
        transport.close()
    assert data["Red conectada"] == "Wendy(AA:BB:CC:DD:EE:FF)"
    assert data["Señal"] == "Normal, 76%"
    assert data["Usuario y contraseña de la página web"] == "admin,clave123"
    assert data["Módulo"].endswith("HF-LPB100")
    allowed = {b"HF-A11ASSISTHREAD", b"+ok", b"AT+WSLK\r", b"AT+WSLQ\r", b"AT+WEBU\r", b"AT+VER\r", b"AT+Q\r"}
    assert set(hf.received) <= allowed, hf.received   # nunca un comando que escriba


async def test_at_read_no_answer(socket_enabled):
    from custom_components.bgh_local.client import async_at_read
    assert await async_at_read(HOST, timeout=0.3) is None



async def test_wifi_signal_sensor(hass, fake_ac):
    """Red y señal reales, leídas por el canal AT al arrancar."""
    loop = asyncio.get_running_loop()
    hf = FakeHF()
    transport, _ = await loop.create_datagram_endpoint(lambda: hf, local_addr=(HOST, 48899))
    try:
        _, ids = await _setup(hass)
        await settle(hass, 1.0)
        eid = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{MAC_TXT}_wifi_signal")
        st = hass.states.get(eid)
        assert st.state == "76" and st.attributes["red"] == "Wendy" and st.attributes["calidad"] == "Normal"
        assert "clave123" not in str(st.attributes)          # la contraseña web nunca va al estado
        assert b"AT+WEBU\r" not in hf.received               # la lectura periódica ni la pide
    finally:
        transport.close()
