"""Read-only schedule families must refuse writes loudly.

Hone Aroma, Scentiment, ScentTech and Aromasound have no schedule-write
frame. Before the capability flag existed, a time-entity edit on those
units went through set_schedule_window, fell past every family branch in
the write dispatch and returned False — which the time entity ignored,
leaving the UI showing a value the device never received.
"""
import asyncio
import unittest
from types import SimpleNamespace

from tests.offline import MODULES


Device = MODULES.device.ScentDiffuserDevice
DeviceType = MODULES.const.DeviceType
HomeAssistantError = MODULES.device.HomeAssistantError


def make_device(device_type):
    return Device(
        ble_address="02:00:00:00:00:0B",
        ble_name="Diffuser-A8",
        device_type=device_type,
    )


class ScheduleWriteRefusalTests(unittest.TestCase):
    def assert_refused(self, device):
        with self.assertRaises(HomeAssistantError):
            asyncio.run(device.set_schedule_window(8, 0, 21, 0))
        with self.assertRaises(HomeAssistantError):
            asyncio.run(
                device.set_schedule(0x7F, 8, 0, 21, 0, 60, 600)
            )

    def test_hone_aroma_refuses_schedule_writes(self):
        self.assert_refused(make_device(DeviceType.HONE_AROMA))

    def test_scentiment_refuses_schedule_writes(self):
        self.assert_refused(make_device(DeviceType.SCENTIMENT))

    def test_capability_flag_follows_the_family(self):
        proto = MODULES.protocol_ble
        self.assertFalse(proto.HoneAromaProtocol().supports_schedule_write)
        self.assertTrue(
            proto.ScentMarketingAkProtocol().supports_schedule_write
        )
        self.assertTrue(
            proto.AromaLinkBleProtocol().supports_schedule_write
        )

    def test_writable_families_pass_the_guard(self):
        # AK keeps its normal path (read-back verification etc.): the
        # refusal must not fire before the family branches.
        device = make_device(DeviceType.SCENT_MARKETING_AK)
        device._require_schedule_write()  # must not raise
        self.assertTrue(device._protocol.supports_schedule_write)
        hone = make_device(DeviceType.HONE_AROMA)
        with self.assertRaises(HomeAssistantError):
            hone._require_schedule_write()


class HoneAromaDetectionTests(unittest.TestCase):
    def test_detects_by_manufacturer_id(self):
        adv = SimpleNamespace(manufacturer_data={1494: b"\x4a\x00"}, local_name=None)
        self.assertTrue(MODULES.protocol_ble._detect_hone_aroma(adv))

    def test_detects_by_name_when_no_mfr_data(self):
        adv = SimpleNamespace(manufacturer_data=None, local_name="Diffuser-A8")
        self.assertTrue(MODULES.protocol_ble._detect_hone_aroma(adv))

    def test_ignores_other_advertisements(self):
        adv = SimpleNamespace(manufacturer_data={}, local_name="Kirona Scent")
        self.assertFalse(MODULES.protocol_ble._detect_hone_aroma(adv))
        self.assertFalse(MODULES.protocol_ble._detect_hone_aroma(None))


if __name__ == "__main__":
    unittest.main()
