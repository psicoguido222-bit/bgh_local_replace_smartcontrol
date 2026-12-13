"""Cliente UDP: comandos al 20910, estado por broadcast en 20911, pedido de estado periódico."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from collections.abc import Callable

from .const import (
    CMD_JOIN,
    COMMAND_PAUSE,
    JOIN_SUBCMD_SCAN,
    POLL_PACKET,
    STALE_AFTER,
    UDP_PORT_COMMAND,
    UDP_PORT_STATUS,
)
from .protocol import Status, build_frame, build_hvac_toggle, build_set_mode, mac_to_bytes, parse_status

_LOGGER = logging.getLogger(__name__)


class _Receiver(asyncio.DatagramProtocol):
    def __init__(self, client: BghLocalClient) -> None:
        self._client = client

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._client._on_datagram(data, addr)


class BghLocalClient:
    """Un aire BGH. Lo identifica por MAC: si cambia de IP, sigue a la IP nueva."""

    def __init__(self, host: str, mac: str) -> None:
        self.host = host
        self.mac = mac_to_bytes(mac)
        self._seq = random.randint(0, 255)
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[Status], None]] = []
        self._taps: list[Callable[[bytes, tuple[str, int]], None]] = []
        self._transport: asyncio.DatagramTransport | None = None
        self.last_status: Status | None = None
        self.last_status_time: float = 0.0

    # --- escucha ------------------------------------------------------------

    async def async_start(self) -> None:
        """Abre el puerto 20911. Falla con OSError si otra integración (bgh_smart) lo tiene."""
        loop = asyncio.get_running_loop()
        self._transport, _ = await loop.create_datagram_endpoint(
            lambda: _Receiver(self), local_addr=("0.0.0.0", UDP_PORT_STATUS)
        )

    async def async_stop(self) -> None:
        if self._transport is not None:
            self._transport.close()
            self._transport = None

    def add_listener(self, callback: Callable[[Status], None]) -> Callable[[], None]:
        self._listeners.append(callback)
        return lambda: self._listeners.remove(callback)

    @property
    def is_fresh(self) -> bool:
        return self.last_status is not None and time.monotonic() - self.last_status_time < STALE_AFTER

    def _on_datagram(self, data: bytes, addr: tuple[str, int]) -> None:
        for tap in list(self._taps):
            tap(data, addr)
        status = parse_status(data)
        if status is None or status.mac != self.mac:
            return
        if addr[0] != self.host:
            _LOGGER.info("El aire %s cambió de IP: %s -> %s", self.mac.hex(":"), self.host, addr[0])
            self.host = addr[0]
        self.last_status = status
        self.last_status_time = time.monotonic()
        for callback in list(self._listeners):
            callback(status)

    # --- envío --------------------------------------------------------------

    def _next_seq(self) -> int:
        # El módulo ignora un comando con la misma secuencia que el anterior.
        self._seq = (self._seq + 1) % 256
        return self._seq

    async def _sendto(self, packet: bytes) -> None:
        loop = asyncio.get_running_loop()
        transport, _ = await loop.create_datagram_endpoint(
            asyncio.DatagramProtocol, remote_addr=(self.host, UDP_PORT_COMMAND)
        )
        try:
            transport.sendto(packet)
            _LOGGER.debug("-> %s %s", self.host, packet.hex())
        finally:
            transport.close()

    async def _command(self, packet: bytes) -> None:
        async with self._lock:
            await self._sendto(packet)
            await asyncio.sleep(COMMAND_PAUSE)
            await self._sendto(POLL_PACKET)  # confirma el cambio con un estado nuevo

    async def async_poll(self) -> None:
        """Pide al aire que publique su estado (no cambia nada en el equipo)."""
        await self._sendto(POLL_PACKET)

    async def async_set_mode(self, mode: int, fan: int, temp_c: float) -> None:
        flags = self.last_status.flags if self.last_status else 0x00
        await self._command(build_set_mode(self.mac, self._next_seq(), mode, fan, temp_c, flags))

    async def async_toggle(self, function_code: int) -> None:
        await self._command(build_hvac_toggle(self.mac, self._next_seq(), function_code))

    async def async_scan_wifi(self, timeout: float = 10.0) -> list[str]:
        """Diagnóstico experimental: pide un escaneo WiFi y junta todo lo que llegue
        del aire (por 20911 o por el puerto de origen) que no sea un estado."""
        received: list[str] = []
        host = self.host

        def tap(data: bytes, addr: tuple[str, int]) -> None:
            if addr[0] == host and parse_status(data) is None:
                received.append(f"[20911] {data.hex()}")

        class _Collector(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                received.append(f"[directo] {data.hex()}")

        packet = build_frame(self.mac, self._next_seq(), CMD_JOIN, bytes([JOIN_SUBCMD_SCAN]), 0x00)
        loop = asyncio.get_running_loop()
        async with self._lock:
            transport, _ = await loop.create_datagram_endpoint(
                _Collector, remote_addr=(self.host, UDP_PORT_COMMAND)
            )
            self._taps.append(tap)
            try:
                transport.sendto(packet)
                await asyncio.sleep(timeout)
            finally:
                self._taps.remove(tap)
                transport.close()
        return received
