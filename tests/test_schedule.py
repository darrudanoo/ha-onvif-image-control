"""Test scheduling policy without Home Assistant or network access."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "schedule", Path(__file__).resolve().parents[1] / "custom_components" / "onvif_imagem" / "schedule.py",
)
schedule = importlib.util.module_from_spec(spec)
spec.loader.exec_module(schedule)


class ScheduleTests(unittest.TestCase):
    def test_native_midpoints(self):
        self.assertEqual(schedule.suggested_value({"minimo": 0, "maximo": 255}), 128)
        self.assertEqual(schedule.suggested_value({"minimo": 0, "maximo": 100}), 50)
        self.assertEqual(schedule.suggested_value({"minimo": 0.2, "maximo": 0.8}), 0.5)

    def test_disabled(self):
        self.assertIsNone(schedule.build_rule({}, "disabled", {}, "Camera"))
        self.assertFalse(schedule.is_due({"frequency": "disabled"}, None, 100))

    def test_independent_intervals(self):
        for freq, seconds in (("hourly", 3600), ("daily", 86400), ("weekly", 604800)):
            rule = schedule.build_rule({}, freq, {"brilho": 128}, "Camera")
            self.assertTrue(schedule.is_due(rule, None, 100))
            record = schedule.record_outcome(rule, None, 100, True)
            self.assertEqual(record["next_due"], 100 + seconds)
            self.assertFalse(schedule.is_due(rule, record, 100 + seconds - 1))
            self.assertTrue(schedule.is_due(rule, record, 100 + seconds))

    def test_unchanged_settings_preserve_revision(self):
        rule = schedule.build_rule({}, "daily", {"brilho": 128}, "Camera")
        same = schedule.build_rule(rule, "daily", {"brilho": 128}, "Renamed")
        self.assertEqual(same["revision"], rule["revision"])
        changed = schedule.build_rule(rule, "weekly", {"brilho": 128}, "Camera")
        self.assertNotEqual(changed["revision"], rule["revision"])
        record = schedule.record_outcome(rule, None, 100, True)
        self.assertTrue(schedule.is_due(changed, record, 101))

    def test_reenable_is_due(self):
        rule = schedule.build_rule({}, "daily", {"brilho": 128}, "Camera")
        self.assertIsNone(schedule.build_rule(rule, "disabled", {}, "Camera"))
        new = schedule.build_rule({}, "daily", {"brilho": 128}, "Camera")
        self.assertNotEqual(new["revision"], rule["revision"])

    def test_retry_backoff_and_recovery(self):
        rule = schedule.build_rule({}, "weekly", {"brilho": 128}, "Camera")
        record = None
        now = 100
        for seconds in (300, 600, 1200, 2400, 3600, 3600):
            record = schedule.record_outcome(rule, record, now, False)
            self.assertEqual(record["next_due"], now + seconds)
            self.assertFalse(schedule.is_due(rule, record, now + seconds - 1))
            now += seconds
        success = schedule.record_outcome(rule, record, now, True)
        self.assertEqual(success["failures"], 0)
        self.assertEqual(success["last_success"], now)
        self.assertEqual(success["next_due"], now + 604800)
