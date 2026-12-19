"""Hone Aroma connect-time frame sequence (device.py _ble_connect).

The family handshake lives inside the generic connect path, which is easy
to extend and easy to forget a line in: the battery query (@BLE05*) was
missing for a live release because nothing asserted the sequence. These
tests mock only the transport and pin what a session must open with.
"""
import asyncio
import unittest
from unittest import mock

from tests.offline import MODULES


Device = MODULES.device.ScentDiffuserDevice
DeviceType = MODULES.const.DeviceType


class FakeClient:
    """Just enough of BleakClient for the connect path."""

    def __init__(self):
        self.is_connected = True

    async def start_notify(self, uuid, callback):
        return None

    async def stop_notify(self, uuid):
        return None


class HoneAromaConnectSequenceTests(unittest.TestCase):
    def _connect(self):
        device = Device(
            ble_address="02:00:00:00:00:0B",
            ble_name="Diffuser-A8",
            device_type=DeviceType.HONE_AROMA,
        )
        sent = []
        client = FakeClient()

        async def fake_establish(*args, **kwargs):
            return client

        async def send(data):
            sent.append(bytes(data))
            return True

        async def no_sleep(_seconds):
            return None

        async def no_gatt():
            return None

        with mock.patch.object(
            MODULES.device, "establish_connection", fake_establish
        ), mock.patch.object(device, "_check_gatt_services", no_gatt), \
                mock.patch.object(device, "_ble_send", send), \
                mock.patch.object(MODULES.device.asyncio, "sleep", no_sleep):
            ok = asyncio.run(device._ble_connect())
        return device, ok, sent

    def test_session_opens_with_clock_then_battery(self):
        device, ok, sent = self._connect()
        self.assertTrue(ok)
        proto = device._protocol
        # Clock first: schedules are time-of-day based on the unit.
        # Prefix/suffix, not equality: build_time_sync stamps datetime.now()
        # and a second boundary between connect and assert would flake.
        self.assertTrue(sent[0].startswith(b"@BLE09"))
        self.assertTrue(sent[0].endswith(b"*"))
        # The battery query last: the unit never pushes charge state on
        # its own, so without it the sensor stays empty.
        self.assertEqual(sent[-1], proto.build_query())
        self.assertEqual(sent[-1], b"@BLE05*")
        # Schedule dumps are NOT queried: read-only family, no consumer.
        self.assertEqual([f for f in sent if f.startswith(b"@BLE08")], [])

    def test_clock_is_not_sent_twice_in_one_session(self):
        _, ok, sent = self._connect()
        self.assertTrue(ok)
        clock = sent[0]
        self.assertEqual(len([f for f in sent if f == clock]), 1)

    def test_no_foreign_family_frames(self):
        # AK PIN login and GW password frames must not leak into the
        # Hone Aroma session.
        _, ok, sent = self._connect()
        self.assertTrue(ok)
        for frame in sent:
            self.assertTrue(frame.startswith(b"@BLE"), frame)


if __name__ == "__main__":
    unittest.main()
