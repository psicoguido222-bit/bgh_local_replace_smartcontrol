"""Armado y parseo de paquetes del módulo BGH. Sin dependencias de Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass

from .const import (
    CMD_HVAC,
    CMD_SET_MODE,
    CMD_STATUS,
    DESTINATION_ENDPOINT,
    HEADER_LEN,
    STATUS_LEN,
    STATUS_OFFSET,
    STATUS_TYPE_HVAC,
)


def mac_to_bytes(mac: str) -> bytes:
    """'AC:CF:23:12:34:56' -> 6 bytes. Acepta ':' '-' o sin separador."""
    digits = "".join(c for c in mac if c in "0123456789abcdefABCDEF")
    if len(digits) != 12 or len(digits) != len(mac.replace(":", "").replace("-", "")):
        raise ValueError(f"MAC inválida: {mac!r}")
    return bytes.fromhex(digits)


def build_frame(
    dst_mac: bytes,
    seq: int,
    command_id: int,
    payload: bytes = b"",
    dst_endpoint: int = DESTINATION_ENDPOINT,
) -> bytes:
    """versión | MAC origen (ceros) | MAC destino | seq | ep origen | ep destino | CommandID | payload."""
    if len(dst_mac) != 6:
        raise ValueError("dst_mac debe tener 6 bytes")
    header = b"\x00" + b"\x00" * 6 + dst_mac + bytes([seq & 0xFF, 0x00, dst_endpoint, command_id])
    assert len(header) == HEADER_LEN
    return header + payload


def encode_temp(celsius: float) -> bytes:
    """Temperatura × 100, entero de 16 bits little endian."""
    value = int(round(celsius * 100))
    if not 0 <= value <= 0x7FFF:
        raise ValueError(f"Temperatura fuera de rango: {celsius}")
    return value.to_bytes(2, "little")


def decode_temp(lo: int, hi: int) -> float:
    """Inversa de encode_temp (con signo, como Portable16ToWORD + conv.i2 en la app)."""
    return int.from_bytes(bytes([lo, hi]), "little", signed=True) / 100.0


def build_set_mode(dst_mac: bytes, seq: int, mode: int, fan: int, temp_c: float, flags: int = 0x00) -> bytes:
    """Comando 0x61: [modo, ventilador, flags, temp lo, temp hi].

    Es el mismo comando que usa la app (HACommand_SetMode) y bgh_smart para modo y temperatura.
    La app manda en flags el valor que vino en el último estado; nosotros hacemos lo mismo.
    """
    payload = bytes([mode & 0xFF, fan & 0xFF, flags & 0xFF]) + encode_temp(temp_c)
    return build_frame(dst_mac, seq, CMD_SET_MODE, payload)


def build_hvac_toggle(dst_mac: bytes, seq: int, function_code: int) -> bytes:
    """Comando 0x62 con 1 byte: alterna swing (0x51) o turbo (0x71)."""
    return build_frame(dst_mac, seq, CMD_HVAC, bytes([function_code]))


@dataclass(frozen=True)
class Status:
    mac: bytes
    mode: int
    fan: int
    flags: int
    current_temp: float
    target_temp: float


def parse_status(packet: bytes) -> Status | None:
    """Parsea un reporte de estado HVAC. Devuelve None para cualquier otro paquete.

    Reporte real de un aire (MAC de ejemplo) (29 bytes):
    00 ACCF23123456 FFFFFFFFFFFF C2 01 00 FD 06 | 01 03 00 F00A C409 | 00000000
    El módulo también manda por 20911 ACKs (22 bytes), respuestas (46-47), descubrimiento (108),
    latidos y mensajes de texto IR-CMD: todos se descartan acá.
    """
    if len(packet) != STATUS_LEN or packet[0] != 0x00:
        return None
    if packet[16] != CMD_STATUS or packet[17] != STATUS_TYPE_HVAC:
        return None
    o = STATUS_OFFSET
    return Status(
        mac=bytes(packet[1:7]),
        mode=packet[o],
        fan=packet[o + 1],
        flags=packet[o + 2],
        current_temp=decode_temp(packet[o + 3], packet[o + 4]),
        target_temp=decode_temp(packet[o + 5], packet[o + 6]),
    )
