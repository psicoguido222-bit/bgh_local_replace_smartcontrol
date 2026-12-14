"""Armado y parseo de paquetes del módulo BGH. Sin dependencias de Home Assistant."""

from __future__ import annotations

import re as _re
from dataclasses import dataclass

from .const import (
    ALARM_CODES,
    CMD_ACK,
    CMD_ALARM,
    CMD_TEXT,
    CMD_VERSION,
    CMD_HVAC,
    CMD_JOIN,
    IR_CODES,
    JOIN_SUBCMD_SCAN_RESPONSE,
    POLL_PACKET,
    POLL_SEQ_INDEX,
    SCAN_ITEM_LEN,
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


def build_poll(seq: int) -> bytes:
    """Pedido de estado (0xE4) con una secuencia nueva."""
    packet = bytearray(POLL_PACKET)
    packet[POLL_SEQ_INDEX] = seq & 0xFF
    return bytes(packet)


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


# --- Mensajes del control remoto (IR-CMD) -----------------------------------

_HEX = _re.compile(r"(?<![0-9a-zA-Z])[0-9a-fA-F]{2}(?![0-9a-zA-Z])")
_STATE_SKIP = {0x6B, 0x0F, 0xE0}  # B2 6B/0F/E0 son swing, direct y sleep, no estado


@dataclass(frozen=True)
class IrMessage:
    mac: bytes
    from_remote: bool          # "IR-CMD": lo recibió del control. ">>": lo emite el módulo.
    text: str
    data: bytes                # bytes Coolix sin los inversos
    codes: frozenset[str]
    has_state_frame: bool      # trae un estado completo (B2 xx yy)


def _coolix_data(raw: bytes) -> bytes:
    """b2 4d 3f c0 c0 3f -> b2 3f c0 (cada byte va seguido de su inverso)."""
    if len(raw) >= 2 and len(raw) % 2 == 0 and all(raw[i] ^ raw[i + 1] == 0xFF for i in range(0, len(raw), 2)):
        return raw[0::2]
    return raw


def parse_ir_message(packet: bytes) -> IrMessage | None:
    """Mensaje de texto del módulo con un código del control remoto, o None."""
    if len(packet) < 20 or packet[0] != 0x00:
        return None
    for marker, remote in ((b"IR-CMD", True), (b">>", False)):
        idx = packet.find(marker)
        if idx >= 13:
            break
    else:
        return None
    text = packet[idx:].split(b"\x00", 1)[0].decode("latin-1").strip()
    if remote:
        m = _re.match(r"IR-CMD\s*<\d+>\s*(.*)", text)
        hexpart = m.group(1) if m else ""
    else:
        hexpart = text.split(",", 1)[1] if "," in text else ""
    raw = bytes(int(h, 16) for h in _HEX.findall(hexpart))
    data = _coolix_data(raw)
    codes = frozenset(name for name, code in IR_CODES.items() if code in data)
    frames = [data[i:i + 3] for i in range(0, len(data) - 2, 3)]
    has_state = any(f[0] == 0xB2 and f[1] not in _STATE_SKIP for f in frames)
    return IrMessage(bytes(packet[1:7]), remote, text, data, codes, has_state)


# --- Otras respuestas --------------------------------------------------------

def parse_version(packet: bytes) -> tuple[str, str] | None:
    """Respuesta a CMD_GET_VERSION: ("BGH-7032", "1.0.0.0"), o None."""
    if len(packet) <= 17 or packet[16] != CMD_VERSION:
        return None
    text = packet[17:].split(b"\x00", 1)[0].decode("latin-1").strip()
    model, _, firmware = text.partition(",")
    return model.strip(), firmware.strip()


def _packet_text(packet: bytes) -> str:
    return packet[17:].split(b"\x00", 1)[0].decode("latin-1").strip()


def describe_response(packet: bytes) -> str:
    """Texto legible de una respuesta cualquiera del módulo (para diagnóstico)."""
    line = packet.hex()
    cmd = packet[16] if len(packet) > 16 else None
    if cmd == CMD_ALARM and len(packet) >= 18:
        line += f"  → alarma {packet[17]:02x}: {ALARM_CODES.get(packet[17], 'desconocida')}"
    elif cmd == CMD_ACK:
        line += "  → aceptado (ACK)"
    elif (version := parse_version(packet)) is not None:
        line += f"  → modelo {version[0]}, firmware {version[1]}"
    elif (ir := parse_ir_message(packet)) is not None:
        line += f"  → «{ir.text}»"
    elif cmd == CMD_TEXT:
        line += f"  → «{_packet_text(packet)}»"
    elif parse_status(packet) is not None:
        line += "  → estado"
    return line


def parse_scan_item(packet: bytes) -> dict | None:
    """Red WiFi de una respuesta al escaneo (formato leído de la app), o None."""
    if len(packet) != SCAN_ITEM_LEN or packet[HEADER_LEN - 1] != CMD_JOIN or packet[HEADER_LEN] != JOIN_SUBCMD_SCAN_RESPONSE:
        return None
    start = HEADER_LEN + 1
    ssid = packet[start:start + 32].split(b"\x00", 1)[0].decode("utf-8", "replace")
    return {"ssid": ssid, "security": packet[start + 33], "encryption": packet[start + 34], "rssi": packet[start + 35]}


# --- Canal AT de Hi-Flying ------------------------------------------------------

def parse_wslk(reply: str | None) -> tuple[str | None, str | None]:
    """'Wendy(7C:F1:7E:2C:45:F)' -> ('Wendy', '7C:F1:7E:2C:45:F'); 'Disconnected' -> (None, None)."""
    if not reply or reply.strip().lower() in ("disconnected", "rf off"):
        return None, None
    m = _re.match(r"^(.*)\(([^()]*)\)\s*$", reply.strip())
    return (m.group(1), m.group(2)) if m else (reply.strip(), None)


def parse_wslq(reply: str | None) -> tuple[int | None, str | None]:
    """'Normal, 66%' -> (66, 'Normal'); 'Disconnected' -> (None, None)."""
    if not reply:
        return None, None
    m = _re.search(r"(\d+)\s*%", reply)
    quality = reply.split(",", 1)[0].strip() if "," in reply else None
    return (int(m.group(1)) if m else None), quality
