"""Device-page identity for the Kirona Scent (AK CY) unit.

The model string and the intensity control mode are what a user actually
looks at on the device page: a bare "Scent Marketing (AK)" hides that the
unit is an A974 CY variant, and a slider over a three-grade ceiling reads
as a continuous control the device does not have.
"""
import unittest

from tests.offline import MODULES


Device = MODULES.device.ScentDiffuserDevice
DeviceType = MODULES.const.DeviceType
NumberMode = MODULES.number.NumberMode


class KironaIdentityTests(unittest.TestCase):
    def make_device(self, name="A974_000F8D50"):
        return Device(
            ble_address="02:00:00:00:00:0C",
            ble_name=name,
            device_type=DeviceType.SCENT_MARKETING_AK,
        )

    def test_model_name_uses_product_name(self):
        device = self.make_device()
        device._protocol._cy_variant = True
        self.assertEqual(device.model_name, "Kirona Scent (CY)")

    def test_model_name_without_cy_tag(self):
        device = self.make_device()
        self.assertEqual(device.model_name, "Kirona Scent")

    def test_model_code_from_ble_name_when_state_silent(self):
        # A unit that never reported a model code still names itself.
        device = self.make_device()
        device._state.model_code = None
        self.assertEqual(device.model_name, "Kirona Scent")

    def test_unmapped_code_keeps_family_and_code(self):
        device = self.make_device(name="ZZ99_00000000")
        self.assertEqual(device.model_name, "Scent Marketing (AK) ZZ99")

    def test_brand_prefix_is_not_a_model_code(self):
        # SA_... names carry a brand prefix, not a model code: no " SA" suffix.
        device = self.make_device(name="SA_Salon_0001")
        self.assertEqual(device.model_name, "Scent Marketing (AK)")

    def test_intensity_mode_box_for_narrow_ceiling(self):
        device = self.make_device()
        device._protocol._v2_max_grade = 3
        entity = MODULES.number.ScentMarketingIntensityNumber(device, None)
        self.assertEqual(entity.mode, NumberMode.BOX)

    def test_intensity_mode_slider_for_wide_ceiling(self):
        device = self.make_device()
        device._protocol._v2_max_grade = 20
        entity = MODULES.number.ScentMarketingIntensityNumber(device, None)
        self.assertEqual(entity.mode, NumberMode.SLIDER)

    def test_scentiment_level_is_a_box(self):
        # Same three-grade story on Scentiment / Hone Aroma level entities.
        device = self.make_device()
        entity = MODULES.number.ScentimentLevelNumber(device, None)
        self.assertEqual(entity.mode, NumberMode.BOX)


if __name__ == "__main__":
    unittest.main()
