"""notifications.py: quiet hours, priorities, and what is sent now or queued.
Nothing is delivered here."""

import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "backend"))

import notifications


def quiet_now(settings):
    """Quiet hours around the current hour and the next, whenever the tests run. A
    fixed window like 0-23 isn't quiet at 23:30."""
    hour = datetime.now().hour
    settings["quiet_hours_start"] = (hour - 1) % 24
    settings["quiet_hours_end"] = (hour + 2) % 24
    return settings


def quiet_later(settings):
    """A quiet-hours window that is certainly not now."""
    hour = datetime.now().hour
    settings["quiet_hours_start"] = (hour + 4) % 24
    settings["quiet_hours_end"] = (hour + 6) % 24
    return settings


class TestQuietHours(unittest.TestCase):

    def test_same_day_window(self):
        settings = {"quiet_hours_start": 22, "quiet_hours_end": 7}
        self.assertFalse(notifications.is_quiet_hours(datetime(2026, 1, 1, 15, 0), settings))
        self.assertTrue(notifications.is_quiet_hours(datetime(2026, 1, 1, 23, 0), settings))

    def test_window_wraps_past_midnight(self):
        settings = {"quiet_hours_start": 22, "quiet_hours_end": 7}
        self.assertTrue(notifications.is_quiet_hours(datetime(2026, 1, 1, 3, 0), settings))
        self.assertFalse(notifications.is_quiet_hours(datetime(2026, 1, 1, 8, 0), settings))

    def test_equal_start_and_end_means_never_quiet(self):
        settings = {"quiet_hours_start": 5, "quiet_hours_end": 5}
        self.assertFalse(notifications.is_quiet_hours(datetime(2026, 1, 1, 5, 0), settings))


class TestSettings(unittest.TestCase):

    def setUp(self):
        notifications.reset()

    def tearDown(self):
        notifications.reset()

    def test_defaults(self):
        settings = notifications.get_settings()
        self.assertEqual(settings["quiet_hours_start"], 22)
        self.assertEqual(settings["quiet_hours_end"], 7)

    def test_save_only_updates_known_keys(self):
        notifications.save_settings({"ntfy_topic": "my-topic", "not_a_real_field": "x"})
        settings = notifications.get_settings()
        self.assertEqual(settings["ntfy_topic"], "my-topic")
        self.assertNotIn("not_a_real_field", settings)


class TestPriorityRouting(unittest.TestCase):

    def setUp(self):
        notifications.reset()
        # no channels are set up, so "sending" does nothing here

    def tearDown(self):
        notifications.reset()

    def test_high_priority_always_sends_even_in_quiet_hours(self):
        settings = notifications.get_settings()
        quiet_now(settings)
        result = notifications.notify("failure", priority="high", settings=settings)
        self.assertTrue(result["sent"])
        self.assertFalse(result["queued"])

    def test_normal_priority_queues_during_quiet_hours(self):
        settings = notifications.get_settings()
        quiet_now(settings)
        result = notifications.notify("done", priority="normal", settings=settings)
        self.assertFalse(result["sent"])
        self.assertTrue(result["queued"])
        self.assertEqual(len(notifications.get_queue()), 1)

    def test_normal_priority_sends_outside_quiet_hours(self):
        settings = notifications.get_settings()
        quiet_later(settings)
        result = notifications.notify("done", priority="normal", settings=settings)
        self.assertTrue(result["sent"])

    def test_rejects_bad_priority(self):
        with self.assertRaises(ValueError):
            notifications.notify("x", priority="urgent-ish")

    def test_flush_queue_empties_it(self):
        settings = notifications.get_settings()
        quiet_now(settings)
        notifications.notify("done", priority="normal", settings=settings)
        result = notifications.flush_queue(settings)
        self.assertEqual(result["flushed"], 1)
        self.assertEqual(notifications.get_queue(), [])


class TestPrintEventHelper(unittest.TestCase):

    def setUp(self):
        notifications.reset()

    def tearDown(self):
        notifications.reset()

    def test_failure_is_always_high_priority(self):
        settings = notifications.get_settings()
        quiet_now(settings)
        result = notifications.notify_print_event("error", "vase.gcode", settings=settings)
        self.assertTrue(result["sent"])

    def test_completed_respects_quiet_hours(self):
        settings = notifications.get_settings()
        quiet_now(settings)
        result = notifications.notify_print_event("completed", "vase.gcode", settings=settings)
        self.assertTrue(result["queued"])

    def test_unknown_status_is_rejected(self):
        with self.assertRaises(ValueError):
            notifications.notify_print_event("sideways", "vase.gcode")


if __name__ == "__main__":
    unittest.main()
