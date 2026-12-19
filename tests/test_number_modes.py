"""Presentation regressions: intensity entities must render as box inputs.

The slider/box miss survived three code reviews because the intent lived
only in notes, not in code or tests: HA renders NumberEntity as a slider
by default, so an absent _attr_mode is valid code and wrong UX. Pin it.
"""
import unittest

from tests.offline import MODULES


class NumberModeTests(unittest.TestCase):
    def test_kirona_intensity_renders_box(self):
        cls = MODULES.number.ScentMarketingIntensityNumber
        self.assertEqual(cls._attr_mode, MODULES.number.NumberMode.BOX)

    def test_scentiment_level_renders_box(self):
        cls = MODULES.number.ScentimentLevelNumber
        # mode is a property there; the getter is self-independent.
        self.assertEqual(cls.mode.fget(None), MODULES.number.NumberMode.BOX)


if __name__ == "__main__":
    unittest.main()