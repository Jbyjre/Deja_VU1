"""
The way back from Snapmaker's screen (onprinter/dvscreen/visit.py): the watcher that runs while Snapmaker's screen is up
brings Deja Vu1's screen back when the computer leaves a new id in Moonraker's database or a finger is held in the bottom
left corner, and never because of an ask or a finger that was already there when it started.
"""
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "onprinter"))

from dvscreen import visit   # noqa: E402


class Client:
    def __init__(self):
        self.value = None
        self.down = False

    def db_get(self, namespace, key):
        if self.down:
            return None, None
        if namespace == "dejavu1" and key == "back" and self.value is not None:
            return True, self.value
        return False, None


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class WatcherCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.flag = os.path.join(self.tmp, "flag")
        with open(self.flag, "w") as fh:
            fh.write("Visiting Snapmaker's screen\n")
        self.client, self.clock = Client(), Clock()
        self.w = visit.Watcher(self.client, None, 320, self.flag, self.clock)

    def step(self, seconds=visit.ASK_EVERY_S):
        self.clock.now += seconds
        return self.w.step(self.clock.now)

    def test_an_ask_waiting_at_the_start_is_not_news_and_a_new_one_brings_the_screen_back(self):
        self.client.value = {"id": "old"}
        self.assertIsNone(self.step())
        self.assertIsNone(self.step())
        self.client.value = {"id": "new"}
        self.assertEqual(self.step(), "back")

    def test_with_nothing_kept_the_first_ask_counts_and_a_silent_moonraker_counts_for_nothing(self):
        self.client.down = True
        self.assertIsNone(self.step())                       # no answer yet: nothing is decided
        self.client.down = False
        self.assertIsNone(self.step())                       # first answer: nothing kept
        self.client.value = ["not", "an", "ask"]
        self.assertIsNone(self.step())
        self.client.value = {"id": "a"}
        self.assertEqual(self.step(), "back")

    def test_the_database_is_read_only_every_few_seconds(self):
        self.assertIsNone(self.step())
        self.client.value = {"id": "a"}
        self.assertIsNone(self.step(0.5))
        self.assertEqual(self.step(visit.ASK_EVERY_S), "back")

    def test_a_fresh_hold_in_the_bottom_left_corner_counts_and_other_touches_do_not(self):
        self.clock.now += visit.QUIET_S
        now = self.clock.now
        self.assertFalse(self.w.held([("down", 10, 310)], now))
        self.assertFalse(self.w.held([("move", 12, 305)], now + visit.HOLD_S - 0.5))
        self.assertTrue(self.w.held([], now + visit.HOLD_S))
        self.w.held([("up", 12, 305)], now + 6)
        self.assertFalse(self.w.held([("down", 300, 310)], now + 7))           # elsewhere
        self.assertFalse(self.w.held([], now + 20))
        self.assertFalse(self.w.held([("down", 10, 310), ("move", 200, 200)], now + 21))   # slid away
        self.assertFalse(self.w.held([], now + 30))

    def test_a_finger_still_down_from_the_hand_over_is_not_a_hold(self):
        now = self.clock.now
        self.assertFalse(self.w.held([("move", 5, 315)], now + 1))             # held over from the 8 s corner hold
        self.assertFalse(self.w.held([("down", 5, 315)], now + 2))             # a press in the quiet start
        self.assertFalse(self.w.held([], now + visit.QUIET_S + visit.HOLD_S))

    def test_the_watcher_stops_when_the_flag_is_gone(self):
        os.remove(self.flag)
        self.assertEqual(self.step(), "gone")

    def test_coming_back_runs_start_sh_on_its_own(self):
        marker = os.path.join(self.tmp, "started")
        script = os.path.join(self.tmp, "start.sh")
        with open(script, "w") as fh:
            fh.write("echo started > '%s'\n" % marker)
        visit.come_back(script, os.path.join(self.tmp, "log"))
        end = time.time() + 10
        while not os.path.exists(marker) and time.time() < end:
            time.sleep(0.05)
        self.assertTrue(os.path.exists(marker))


@unittest.skipIf(os.name == "nt", "the printer's scripts are shell scripts")
class WholeWayBack(unittest.TestCase):
    def test_the_watcher_against_moonraker_brings_the_screen_back_once_asked(self):
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
        sys.path.insert(0, HERE)
        import fake_moonraker
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        fake = fake_moonraker.FakeMoonraker()
        self.addCleanup(fake.close)
        flag, marker, script = (os.path.join(tmp, n) for n in ("flag", "started", "start.sh"))
        with open(flag, "w") as fh:
            fh.write("Visiting\n")
        with open(script, "w") as fh:
            fh.write("echo started > '%s'\n" % marker)
        from dvscreen import moon
        w = visit.Watcher(moon.Moonraker(fake.url), None, 320, flag)
        self.assertIsNone(w.step(0.0))
        fake.database.setdefault("dejavu1", {})["back"] = {"id": "abc"}
        self.assertEqual(w.step(10.0), "back")
        visit.come_back(script)
        end = time.time() + 10
        while not os.path.exists(marker) and time.time() < end:
            time.sleep(0.05)
        self.assertTrue(os.path.exists(marker))


if __name__ == "__main__":
    unittest.main()
