"""Cliente UDP de un aire BGH.

- Comandos al puerto 20910. Estado y mensajes del módulo por broadcast en el 20911.
- Mantiene el estado real (modo, ventilador, temperaturas) y el estado asumido de las
  funciones que el aire no informa (swing, turbo, eco, sleep, display). Estas últimas se
  corrigen solas cuando el módulo publica un código del control remoto (IR-CMD).
"""

from __future__ import annotations

import asyncio
import logging
import random
import socket
import time
from collections.abc import Callable

from .const import (
    AT_PASSWORD,
    AT_PORT,
    AT_READ_COMMANDS,
    AT_WIFI_COMMANDS,
    CMD_GET_VERSION,
    CMD_JOIN,
    COMMAND_PAUSE,
    DESTINATION_ENDPOINT,
    DISCOVERY_TARGET,  # noqa: F401  (las pruebas lo reemplazan por 127.0.0.1)
    DISCOVERY_TIMEOUT,
    DUPLICATE_WINDOW,
    ECHO_WINDOW,
    HVAC_TOGGLE_SWING,
    HVAC_TOGGLE_TURBO,
    JOIN_SUBCMD_SCAN,
    MODULE_MODE_COOL,
    MODULE_MODE_OFF,
    STALE_AFTER,
    UDP_PORT_COMMAND,
    UDP_PORT_STATUS,
)
from .protocol import (
    IrMessage,
    Status,
    build_frame,
    build_poll,
    build_hvac_toggle,
    build_set_mode,
    mac_to_bytes,
    parse_ir_message,
    parse_version,
    parse_wslk,
    parse_wslq,
    parse_status,
)

_LOGGER = logging.getLogger(__name__)

TOGGLE_FOR = {HVAC_TOGGLE_SWING: "swing", HVAC_TOGGLE_TURBO: "turbo"}


def _status_socket() -> socket.socket:
    """Socket en 20911 compartible (SO_REUSEADDR): permite descubrir aires mientras otra
    entrada, o bgh_smart, también escucha. Los estados llegan por broadcast a todos."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.bind(("0.0.0.0", UDP_PORT_STATUS))
    sock.setblocking(False)
    return sock


class _Receiver(asyncio.DatagramProtocol):
    def __init__(self, on_data: Callable[[bytes, tuple[str, int]], None]) -> None:
        self._on_data = on_data

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._on_data(data, addr)


async def async_send(host: str, packet: bytes, broadcast: bool = False) -> None:
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(
        asyncio.DatagramProtocol, remote_addr=(host, UDP_PORT_COMMAND), allow_broadcast=broadcast
    )
    try:
        transport.sendto(packet)
        _LOGGER.debug("-> %s %s", host, packet.hex())
    finally:
        transport.close()


async def async_discover(target: str, timeout: float = DISCOVERY_TIMEOUT) -> dict[str, str]:
    """Pide el estado a `target` (una IP o broadcast) y devuelve {mac 'aa:bb:..': ip}
    de cada aire BGH que responda."""
    found: dict[str, str] = {}

    def on_data(data: bytes, addr: tuple[str, int]) -> None:
        if (st := parse_status(data)) is not None:
            found.setdefault(st.mac.hex(":"), addr[0])

    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(lambda: _Receiver(on_data), sock=_status_socket())
    try:
        await async_send(target, build_poll(random.randint(0, 255)), broadcast=target.endswith(".255"))
        await asyncio.sleep(timeout)
    finally:
        transport.close()
    return found


async def async_at_read(host: str, timeout: float = 2.0,
                        commands: tuple[str, ...] | None = None) -> dict[str, str] | None:
    """Lee datos del módulo por el canal AT de Hi-Flying (UDP 48899).

    Solo manda la contraseña del canal, los comandos de lectura de AT_READ_COMMANDS y
    AT+Q para salir. Devuelve None si el módulo no responde al canal."""
    queue: asyncio.Queue[bytes] = asyncio.Queue()
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(
        lambda: _Receiver(lambda d, a: queue.put_nowait(d)), remote_addr=(host, AT_PORT)
    )

    async def ask(data: bytes, wait: float) -> str | None:
        while not queue.empty():
            queue.get_nowait()
        transport.sendto(data)
        try:
            reply = await asyncio.wait_for(queue.get(), wait)
        except TimeoutError:
            return None
        return reply.decode("latin-1").strip()

    try:
        hello = await ask(AT_PASSWORD, timeout)
        if hello is None:
            return None
        result = {"Módulo": hello}
        transport.sendto(b"+ok")
        await asyncio.sleep(0.2)
        for cmd, label in AT_READ_COMMANDS.items():
            if commands is not None and cmd not in commands:
                continue
            reply = await ask(cmd.encode() + b"\r", timeout)
            if reply is not None:
                result[label] = reply.removeprefix("+ok=").removeprefix("+ok").strip() or reply
        transport.sendto(b"AT+Q\r")   # vuelve al modo normal
        return result
    finally:
        transport.close()


class BghLocalClient:
    """Un aire BGH, identificado por MAC (si cambia de IP, sigue a la IP nueva)."""

    def __init__(self, host: str, mac: str) -> None:
        self.host = host
        self.mac = mac_to_bytes(mac)
        self._seq = random.randint(0, 255)
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []
        self._taps: list[Callable[[bytes, tuple[str, int]], None]] = []
        self._transport: asyncio.DatagramTransport | None = None
        self._sent_toggle: dict[str, float] = {}
        self._last_packet: tuple[bytes, float] = (b"", 0.0)
        self.last_status: Status | None = None
        self.last_status_time = 0.0
        self.last_seen = 0.0   # último paquete de cualquier tipo recibido del aire
        self._was_fresh = False
        self.extras: dict[str, bool] = {"swing": False, "turbo": False, "eco": False, "sleep": False, "led": True}
        self.last_ir: IrMessage | None = None
        self.model: str | None = None      # p. ej. "BGH-7032"
        self.firmware: str | None = None   # p. ej. "1.0.0.0"
        self.wifi: dict | None = None      # red, ap, senal, calidad, leido (canal AT)

    # --- escucha ------------------------------------------------------------

    async def async_start(self) -> None:
        loop = asyncio.get_running_loop()
        self._transport, _ = await loop.create_datagram_endpoint(
            lambda: _Receiver(self._on_datagram), sock=_status_socket()
        )

    async def async_stop(self) -> None:
        if self._transport is not None:
            self._transport.close()
            self._transport = None

    def add_listener(self, callback: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(callback)
        return lambda: self._listeners.remove(callback)

    def _notify(self) -> None:
        for callback in list(self._listeners):
            callback()

    @property
    def is_fresh(self) -> bool:
        """Disponible si el aire mandó algo (estado, latido, mensaje) hace poco."""
        return self.last_status is not None and time.monotonic() - self.last_seen < STALE_AFTER

    def check_stale(self) -> None:
        """Avisa a las entidades si el aire pasó a no disponible (o volvió)."""
        if self.is_fresh != self._was_fresh:
            self._was_fresh = self.is_fresh
            self._notify()

    def set_extra(self, name: str, value: bool, notify: bool = True) -> None:
        if self.extras.get(name) != value:
            self.extras[name] = value
            if notify:
                self._notify()

    def _on_datagram(self, data: bytes, addr: tuple[str, int]) -> None:
        for tap in list(self._taps):
            tap(data, addr)
        if addr[0] == self.host:
            self.last_seen = time.monotonic()
        if len(data) < 7 or data[1:7] != self.mac:
            return
        self.last_seen = time.monotonic()
        if addr[0] != self.host:
            _LOGGER.info("El aire %s cambió de IP: %s -> %s", self.mac.hex(":"), self.host, addr[0])
            self.host = addr[0]
        if (status := parse_status(data)) is not None:
            self._apply_status(status)
        elif (ir := parse_ir_message(data)) is not None:
            now = time.monotonic()
            if self._last_packet[0] == data and now - self._last_packet[1] < DUPLICATE_WINDOW:
                return  # el módulo repite el mismo mensaje
            self._last_packet = (data, now)
            self._apply_ir(ir, now)

    def _apply_status(self, status: Status) -> None:
        self.last_status = status
        self.last_status_time = time.monotonic()
        self._was_fresh = True
        if status.mode != MODULE_MODE_COOL:
            self.extras["turbo"] = False   # turbo solo existe en frío
        if status.mode == MODULE_MODE_OFF:
            self.extras["eco"] = False     # supuesto: apagar el aire cancela eco y sleep
            self.extras["sleep"] = False
        self._notify()

    def _apply_ir(self, ir: IrMessage, now: float) -> None:
        """Actualiza swing/turbo/eco/sleep/display con un código del control remoto."""
        _LOGGER.debug("IR %s: %s %s", "control" if ir.from_remote else "módulo", ir.text, sorted(ir.codes))
        self.last_ir = ir
        for name in ("swing", "turbo"):
            if name in ir.codes and now - self._sent_toggle.get(name, 0.0) > ECHO_WINDOW:
                if name == "turbo" and self.last_status and self.last_status.mode != MODULE_MODE_COOL:
                    continue
                self.extras[name] = not self.extras[name]
        if "led" in ir.codes:
            self.extras["led"] = not self.extras["led"]
        if "eco_on" in ir.codes:
            self.extras["eco"] = True
        elif "eco_off" in ir.codes:
            self.extras["eco"] = False
        if "sleep" in ir.codes:
            self.extras["sleep"] = True
        elif ir.has_state_frame:
            # Supuesto (visto en las capturas): al apagar sleep el control manda el
            # estado sin el código de sleep. Cualquier estado sin sleep lo da por apagado.
            self.extras["sleep"] = False
        self._notify()

    # --- envío --------------------------------------------------------------

    def _next_seq(self) -> int:
        self._seq = (self._seq + 1) % 256  # el módulo ignora una secuencia repetida
        return self._seq

    async def _command(self, packet: bytes) -> None:
        async with self._lock:
            await async_send(self.host, packet)
            await asyncio.sleep(COMMAND_PAUSE)
            await async_send(self.host, build_poll(self._next_seq()))  # confirma con un estado nuevo

    async def async_poll(self) -> None:
        await async_send(self.host, build_poll(self._next_seq()))

    async def async_set_mode(self, mode: int, fan: int, temp_c: float) -> None:
        flags = self.last_status.flags if self.last_status else 0x00
        await self._command(build_set_mode(self.mac, self._next_seq(), mode, fan, temp_c, flags))

    async def async_toggle(self, function_code: int) -> None:
        """Manda un toggle (swing/turbo). No cambia el estado asumido: eso lo decide quien llama."""
        self._sent_toggle[TOGGLE_FOR[function_code]] = time.monotonic()
        await self._command(build_hvac_toggle(self.mac, self._next_seq(), function_code))

    async def async_send_raw(self, command_id: int, payload: bytes, wait: float = 3.0,
                             dst_endpoint: int = DESTINATION_ENDPOINT) -> list[bytes]:
        """Diagnóstico: manda un comando cualquiera y junta todo lo que conteste el aire
        (por 20911 o directo), salvo los estados periódicos."""
        packet = build_frame(self.mac, self._next_seq(), command_id, payload, dst_endpoint)
        return await self._send_and_collect(packet, wait)

    async def async_read_version(self, wait: float = 2.0) -> None:
        """Lee modelo y firmware del módulo (comando E1). Si no responde, quedan en None."""
        for packet in await self.async_send_raw(CMD_GET_VERSION, b"", wait):
            if (version := parse_version(packet)) is not None:
                self.model, self.firmware = version
                return

    async def async_read_wifi(self) -> None:
        """Lee red conectada y señal por el canal AT (solo lectura). Si no responde, None."""
        from datetime import datetime, timezone

        data = await async_at_read(self.host, commands=AT_WIFI_COMMANDS)
        if data is None:
            self.wifi = None
        else:
            red, ap = parse_wslk(data.get(AT_READ_COMMANDS["AT+WSLK"]))
            senal, calidad = parse_wslq(data.get(AT_READ_COMMANDS["AT+WSLQ"]))
            self.wifi = {"red": red, "ap": ap, "senal": senal, "calidad": calidad,
                         "leido": datetime.now(timezone.utc).isoformat()}
        self._notify()

    async def async_scan_wifi(self, wait: float = 10.0) -> list[bytes]:
        """Diagnóstico experimental: pide al módulo la lista de redes WiFi."""
        packet = build_frame(self.mac, self._next_seq(), CMD_JOIN, bytes([JOIN_SUBCMD_SCAN]), 0x00)
        return await self._send_and_collect(packet, wait)

    async def _send_and_collect(self, packet: bytes, wait: float) -> list[bytes]:
        received: list[bytes] = []
        host = self.host

        def tap(data: bytes, addr: tuple[str, int]) -> None:
            if addr[0] == host and parse_status(data) is None:
                received.append(data)

        loop = asyncio.get_running_loop()
        async with self._lock:
            transport, _ = await loop.create_datagram_endpoint(
                lambda: _Receiver(lambda d, a: received.append(d)), remote_addr=(host, UDP_PORT_COMMAND)
            )
            self._taps.append(tap)
            try:
                transport.sendto(packet)
                _LOGGER.debug("-> %s %s (diagnóstico)", host, packet.hex())
                await asyncio.sleep(wait)
            finally:
                self._taps.remove(tap)
                transport.close()
        return received
