"""The Yale-style hold-connection option keeps the BLE link open.

Default off: commands release the link after idle so battery-powered
units sleep and the vendor app stays usable. Opt-in per config entry:
fast commands and live pushed state, at the cost of battery, vendor-app
access and one adapter connection slot.
"""
import asyncio
import unittest
from types import SimpleNamespace
from unittest import mock

from tests.offline import MODULES


Device = MODULES.device.ScentDiffuserDevice
DeviceType = MODULES.const.DeviceType


class HoldConnectionTests(unittest.TestCase):
    def make_device(self):
        return Device(
            ble_address="02:00:00:00:00:0B",
            ble_name="Diffuser-A8",
            device_type=DeviceType.HONE_AROMA,
        )

    def test_off_by_default(self):
        self.assertFalse(self.make_device().hold_connection)

    def _flow(self, connection_mode, device_type):
        return MODULES.config_flow.ScentDiffuserOptionsFlow(
            SimpleNamespace(
                data={"connection_mode": connection_mode,
                      MODULES.const.CONF_DEVICE_TYPE: device_type},
                options={},
            )
        )

    def test_options_schema_keys_per_connection_mode(self):
        # The schema branch itself (which toggle renders) is part of the
        # contract: hold exists for BLE entries only.
        ble_form = asyncio.run(
            self._flow("ble", "hone_aroma").async_step_init(None))
        cloud_form = asyncio.run(
            self._flow("cloud", "hone_aroma").async_step_init(None))
        ble_keys = set(ble_form["data_schema"])
        cloud_keys = set(cloud_form["data_schema"])
        self.assertIn("hold_connection", ble_keys)
        self.assertIn(MODULES.const.CONF_REFRESH_INTERVAL, ble_keys)
        self.assertNotIn("hold_connection", cloud_keys)

    def test_cloud_entry_options_submit_without_hold_key(self):
        # The schema only renders hold_connection for BLE entries; the
        # options write must not KeyError on cloud submissions. hone_aroma
        # keeps refresh/oil out of the form so {} is a faithful payload.
        flow = self._flow("cloud", "hone_aroma")
        result = asyncio.run(flow.async_step_init({}))
        self.assertNotIn("hold_connection", result["data"])

    def test_ble_entry_options_keep_hold_key(self):
        flow = self._flow("ble", "hone_aroma")
        # hone_aroma has periodic refresh, so the real form also carries the
        # interval; the hold key must survive the write.
        result = asyncio.run(flow.async_step_init(
            {"hold_connection": True,
             MODULES.const.CONF_REFRESH_INTERVAL: 300}))
        self.assertTrue(result["data"]["hold_connection"])

    def test_held_device_never_schedules_disconnect(self):
        device = self.make_device()
        device.hold_connection = True
        device._schedule_disconnect()
        self.assertIsNone(device._ble_disconnect_task)

    def test_idle_device_schedules_disconnect(self):
        device = self.make_device()

        async def no_op():
            return None

        async def scenario():
            with mock.patch.object(device, "_delayed_disconnect", no_op):
                device._schedule_disconnect()
                self.assertIsNotNone(device._ble_disconnect_task)
                device._ble_disconnect_task.cancel()

        asyncio.run(scenario())

    def test_delayed_disconnect_respects_a_late_opt_in(self):
        # The option switched on while a disconnect task was already
        # pending: the sleep completes, the link must stay open.
        device = self.make_device()
        device.hold_connection = True
        teardown = mock.AsyncMock()
        with mock.patch.object(device, "_teardown_ble_client", teardown), \
                mock.patch.object(MODULES.device.asyncio, "sleep",
                                  new=mock.AsyncMock()), \
                mock.patch.object(device, "_ble_lock", asyncio.Lock()):
            asyncio.run(device._delayed_disconnect())
        teardown.assert_not_awaited()

    def test_delayed_disconnect_releases_when_off(self):
        device = self.make_device()
        teardown = mock.AsyncMock()
        with mock.patch.object(device, "_teardown_ble_client", teardown), \
                mock.patch.object(MODULES.device.asyncio, "sleep",
                                  new=mock.AsyncMock()), \
                mock.patch.object(device, "_ble_lock", asyncio.Lock()):
            asyncio.run(device._delayed_disconnect())
        teardown.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
