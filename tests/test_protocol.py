"""Pruebas del protocolo con paquetes reales. Sin Home Assistant.

Ejecutar desde la raíz del repo:  python3 -m unittest discover -s tests -v
"""

import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG_DIR = ROOT / "custom_components" / "bgh_local"

# Carga const y protocol sin ejecutar __init__.py (que importa Home Assistant).
pkg = types.ModuleType("bgh_local")
pkg.__path__ = [str(PKG_DIR)]
sys.modules["bgh_local"] = pkg

from bgh_local import const, protocol  # noqa: E402

MAC = protocol.mac_to_bytes("AC:CF:23:12:34:56")

# Reporte real de un aire (con MAC de ejemplo) (frío, ventilador alto, 28 °C ambiente, 25 °C objetivo)
REAL_STATUS = bytes.fromhex("00accf23123456ffffffffffffc20100fd06010300f00ac40900000000")


class FrameTests(unittest.TestCase):
    def test_swing_toggle_matches_packet_tested_on_the_ac(self):
        frame = protocol.build_hvac_toggle(MAC, 0x20, const.HVAC_TOGGLE_SWING)
        self.assertEqual(frame.hex(), "00000000000000accf231234562000016251")

    def test_turbo_toggle(self):
        frame = protocol.build_hvac_toggle(MAC, 0x21, const.HVAC_TOGGLE_TURBO)
        self.assertEqual(frame.hex(), "00000000000000accf231234562100016271")

    def test_seq_wraps(self):
        self.assertEqual(protocol.build_hvac_toggle(MAC, 0x1FF, 0x71)[13], 0xFF)

    def test_poll_packet_is_the_verified_one(self):
        self.assertEqual(const.POLL_PACKET.hex(), "00000000000000accf23aa3190590001e4")
        self.assertEqual(const.POLL_PACKET[16], const.CMD_POLL)


class SetModeTests(unittest.TestCase):
    def test_matches_bgh_smart_temperature_command(self):
        # bgh_smart (funciona con tu aire): 00000000000000{id}81 00 01 61 [modo][vent] 00 [temp lo][temp hi]
        frame = protocol.build_set_mode(MAC, 0x81, const.MODULE_MODE_COOL, const.MODULE_FAN_HIGH, 25)
        self.assertEqual(frame.hex(), "00000000000000accf2312345681000161010300c409")
        self.assertEqual(len(frame), 22)

    def test_off_and_auto_values(self):
        off = protocol.build_set_mode(MAC, 1, const.MODULE_MODE_OFF, const.MODULE_FAN_AUTO, 24)
        self.assertEqual(off[17:20], bytes([0x00, 0xFE, 0x00]))
        auto = protocol.build_set_mode(MAC, 1, const.MODULE_MODE_AUTO, const.MODULE_FAN_LOW, 24)
        self.assertEqual(auto[17], 0xFE)

    def test_flags_are_passed_through(self):
        frame = protocol.build_set_mode(MAC, 1, 1, 3, 24, flags=0x08)
        self.assertEqual(frame[19], 0x08)

    def test_temperature_encoding(self):
        self.assertEqual(protocol.encode_temp(17), bytes.fromhex("a406"))
        self.assertEqual(protocol.encode_temp(30), bytes.fromhex("b80b"))
        with self.assertRaises(ValueError):
            protocol.encode_temp(-1)


class StatusTests(unittest.TestCase):
    def test_real_status_from_the_ac(self):
        st = protocol.parse_status(REAL_STATUS)
        self.assertIsNotNone(st)
        self.assertEqual(st.mac, MAC)
        self.assertEqual(st.mode, const.MODULE_MODE_COOL)
        self.assertEqual(st.fan, const.MODULE_FAN_HIGH)
        self.assertEqual(st.flags, 0)
        self.assertAlmostEqual(st.current_temp, 28.0)
        self.assertAlmostEqual(st.target_temp, 25.0)

    def test_bgh_smart_readme_example(self):
        st = protocol.parse_status(bytes.fromhex("00accf2346a750ffffffffffff370100fd060103006009980800000000"))
        self.assertAlmostEqual(st.current_temp, 24.0)
        self.assertAlmostEqual(st.target_temp, 22.0)

    def test_rejects_other_packets(self):
        self.assertIsNone(protocol.parse_status(REAL_STATUS[:22]))         # ACK de 22 bytes
        self.assertIsNone(protocol.parse_status(REAL_STATUS + b"\x00" * 18))  # 47 bytes
        bad_cmd = bytearray(REAL_STATUS); bad_cmd[16] = 0xF5
        self.assertIsNone(protocol.parse_status(bytes(bad_cmd)))            # mensaje IR-CMD u otro
        bad_type = bytearray(REAL_STATUS); bad_type[17] = 0x03
        self.assertIsNone(protocol.parse_status(bytes(bad_type)))
        self.assertIsNone(protocol.parse_status(b"\x00\x00\xf5" + b">> COOL 25".ljust(26)))


class MacTests(unittest.TestCase):
    def test_formats(self):
        for text in ("AC:CF:23:12:34:56", "ac-cf-23-12-34-56", "accf23123456"):
            self.assertEqual(protocol.mac_to_bytes(text), MAC)

    def test_invalid(self):
        for text in ("AC:CF:23:12:34", "ZZ:CF:23:12:34:56", ""):
            with self.assertRaises(ValueError):
                protocol.mac_to_bytes(text)


if __name__ == "__main__":
    unittest.main()
