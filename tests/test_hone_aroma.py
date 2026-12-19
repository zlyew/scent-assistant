"""Purohouse "Scent Mate" ASCII @BLE protocol (Hone Aroma / Diffuser-A8)."""
import unittest

from tests.offline import MODULES


protocol_ble = MODULES.protocol_ble
Protocol = protocol_ble.HoneAromaProtocol


class HoneAromaProtocolTest(unittest.TestCase):
    def setUp(self):
        self.p = Protocol()

    def test_identity(self):
        self.assertEqual(self.p.write_char_uuid,
                         "0000ff02-0000-1000-8000-00805f9b34fb")
        self.assertEqual(self.p.notify_char_uuid,
                         "0000ff01-0000-1000-8000-00805f9b34fb")

    def test_power_frames(self):
        self.assertEqual(self.p.build_power(False), b"@BLE000*")
        self.assertEqual(self.p.build_power(True), b"@BLE001*")

    def test_power_on_expands_to_vendor_sequence(self):
        # The vendor app sends three frames; wire_chunks must emit all three.
        self.assertEqual(
            self.p.wire_chunks(self.p.build_power(True)),
            [b"@BLE001*", b"@BLE02C*", b"@BLE043*"],
        )
        self.assertEqual(self.p.wire_chunks(self.p.build_power(False)),
                         [b"@BLE000*"])

    def test_control_frames(self):
        self.assertEqual(self.p.build_intensity(2), b"@BLE02M*")
        self.assertEqual(self.p.build_light(True), b"@BLE041*")
        self.assertEqual(self.p.build_light(False), b"@BLE040*")
        self.assertEqual(self.p.build_light_mode("breath"), b"@BLE042*")
        with self.assertRaises(ValueError):
            self.p.build_intensity(9)

    def test_battery_frame(self):
        # App-session push carries the percent; query replies omit it.
        self.assertEqual(
            self.p.parse_notification(b"@BLE050088*"),
            {"has_battery": True, "charge_state": "discharging", "battery": 88},
        )
        # 2-digit percent (10-char reply) parses too: the live pillar showed
        # charge state but an unavailable battery while this slice was fixed.
        self.assertEqual(
            self.p.parse_notification(b"@BLE05085*"),
            {"has_battery": True, "charge_state": "discharging", "battery": 85},
        )
        # Variable-length pct is the rule, not the exception: 1-digit and
        # 3-digit (incl. 100) shapes must parse as well.
        self.assertEqual(
            self.p.parse_notification(b"@BLE0505*"),
            {"has_battery": True, "charge_state": "discharging", "battery": 5},
        )
        self.assertEqual(
            self.p.parse_notification(b"@BLE050100*"),
            {"has_battery": True, "charge_state": "discharging", "battery": 100},
        )
        self.assertEqual(
            self.p.parse_notification(b"@BLE050*"),
            {"has_battery": True, "charge_state": "discharging"},
        )
        self.assertEqual(
            self.p.parse_notification(b"@BLE051095*")["charge_state"], "charging"
        )

    def test_light_state_push(self):
        self.assertEqual(
            self.p.parse_notification(b"@BLE032*"),
            {"light_on": True, "light_mode": "breath"},
        )
        self.assertEqual(
            self.p.parse_notification(b"@BLE030*"),
            {"light_on": False, "light_mode": "off"},
        )

    def test_time_sync_and_schedule_queries(self):
        ts = self.p.build_time_sync()
        self.assertTrue(ts.startswith(b"@BLE09"))
        self.assertTrue(ts.endswith(b"*"))
        self.assertEqual(len(ts), 6 + 14 + 1)

    def test_query_is_battery_read(self):
        self.assertEqual(self.p.build_query(), b"@BLE05*")

    def test_heartbeat_carries_no_state(self):
        self.assertEqual(self.p.parse_notification(b"@BLE09*"), {})

    def test_intensity_echo(self):
        self.assertEqual(self.p.parse_notification(b"@BLE02L*"), {"level": 1})
        self.assertEqual(self.p.parse_notification(b"@BLE02M*"), {"level": 2})
        self.assertEqual(self.p.parse_notification(b"@BLE02H*"), {"level": 3})

    def test_power_and_light_status(self):
        self.assertEqual(self.p.parse_notification(b"@BLE000*"),
                         {"power": False, "phase": "off"})
        self.assertEqual(self.p.parse_notification(b"@BLE001*"),
                         {"power": True, "phase": "idle"})
        self.assertTrue(self.p.parse_notification(b"@BLE041*")["light_on"])
        self.assertEqual(self.p.parse_notification(b"@BLE042*")["light_mode"],
                         "breath")

    def test_schedule_dump(self):
        # count digit at index 13; one slot: 8=enabled, 2=Med, 08:00 -> 21:00
        frame = "@BLE07" + "0" * 7 + "1" + "82" + "0800" + "1500" + "*"
        out = self.p.parse_notification(frame.encode())
        setups = out["schedules"]
        self.assertTrue(out["schedule_enabled"])
        slot = setups[0].slots[0]
        self.assertTrue(slot.enabled)
        self.assertEqual(slot.concentration, 2)
        self.assertEqual((slot.start_hour, slot.start_minute), (8, 0))
        self.assertEqual((slot.end_hour, slot.end_minute), (21, 0))

    def test_malformed_dump(self):
        self.assertEqual(self.p.parse_notification(b"@BLE07x"), {})
        self.assertEqual(self.p.parse_notification(b"@BLE07"), {})

    def test_unknown_frame_ignored(self):
        self.assertEqual(self.p.parse_notification(b"hello"), {})
        self.assertEqual(self.p.parse_notification(b"\xff\xfe"), {})

    def test_periodic_refresh_enabled(self):
        """Battery is query-only: without a timed refresh the sensor
        would never fill after the first session."""
        self.assertTrue(self.p.periodic_refresh)

    def test_get_protocol_dispatches_hone_aroma(self):
        """get_protocol must know every family; a missing branch crashed
        setup with ValueError on the first live install of this family."""
        const = MODULES.const
        self.assertIsInstance(
            protocol_ble.get_protocol(const.DeviceType.HONE_AROMA), Protocol)


if __name__ == "__main__":
    unittest.main()
