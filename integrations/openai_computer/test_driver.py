import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("driver", Path(__file__).with_name("driver.py"))
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class DriverTests(unittest.TestCase):
    def test_screenshot_allowed_without_clicks(self):
        self.assertTrue(driver.is_allowed(SimpleNamespace(type="screenshot"), False))

    def test_clicks_require_opt_in_and_no_modifiers(self):
        click = SimpleNamespace(type="click", button="left", keys=[])
        self.assertFalse(driver.is_allowed(click, False))
        self.assertTrue(driver.is_allowed(click, True))
        click.keys = ["CTRL"]
        self.assertFalse(driver.is_allowed(click, True))
        click.keys = []
        click.button = "right"
        self.assertFalse(driver.is_allowed(click, True))

    def test_other_actions_are_rejected(self):
        for kind in ("type", "keypress", "drag", "move", "scroll", "double_click"):
            self.assertFalse(driver.is_allowed(SimpleNamespace(type=kind), True))

    def test_display_layout_change_is_rejected(self):
        original = [{"left": -100, "top": 0, "width": 100, "height": 100}]
        changed = [{"left": 0, "top": 0, "width": 100, "height": 100}]
        with patch.object(driver, "displays", side_effect=[original, changed]):
            instance = driver.WindowsDriver(1, False)
            with self.assertRaises(RuntimeError):
                instance.checked_bounds()


if __name__ == "__main__":
    unittest.main()
