"""Taps every button on every page of the printer's own screen. Each one has to
do something, and when the printer refuses, the screen has to say why."""

import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "onprinter"))

from dvscreen import canvas, sim

REFUSAL = "Must home axis first"


class Refusing(sim.FakeClient):
    """A printer that answers every command with a no."""

    def command(self, what, wait=None, **params):
        super().command(what, wait, **params)
        return False, REFUSAL


class Words(canvas.Canvas):
    """A canvas that remembers the words drawn on it."""

    def __init__(self):
        super().__init__(480, 320)
        self.said = []

    def text(self, x, y, s, *a, **k):
        self.said.append(str(s))
        return super().text(x, y, s, *a, **k)


def opened(scene, look, client=None):
    _name, state, first, second = scene
    app = sim.make(copy.deepcopy(state), look)
    sim._run(app, first, second)
    if client:
        app.client = client
    draw(app)
    return app


def draw(app):
    cv = Words()
    app.render(cv)
    return cv


def tapped(scene, look, action, arg):
    """(did it do something, did it ask the printer for something)"""
    app = opened(scene, look)
    before = bytes(draw(app).buf)
    was = (len(app.client.sent), app.toast, repr(app.settings.data), app.exit_code)
    app.act(action, arg)
    now = (len(app.client.sent), app.toast, repr(app.settings.data), app.exit_code)
    return bytes(draw(app).buf) != before or now != was, len(app.client.sent) > was[0]


class EveryButton(unittest.TestCase):

    def check(self, look):
        seen, taps = set(), 0
        for scene in sim.scenes():
            # The finger moves the layer slider while it is down (touch_event), so
            # the tap at the end has nothing left to do.
            hits = {(h[4], repr(h[5])): h[5] for h in opened(scene, look).hits
                    if h[4] != "live_layer"}
            works, sends = {}, {}
            for (action, shown), arg in hits.items():
                works[action, shown], sends[action, shown] = tapped(scene, look, action, arg)
                taps += 1
            for action, shown in hits:
                # The option that is already chosen changes nothing: the others
                # of its row do.
                row = any(ok for (a, s), ok in works.items() if a == action and s != shown)
                self.assertTrue(works[action, shown] or row,
                                "%s, %s: %s %s does nothing" % (look, scene[0], action, shown))
            for (action, shown), asked in sends.items():
                if not asked or (action, shown) in seen:
                    continue
                seen.add((action, shown))
                app = opened(scene, look, Refusing())
                app.act(action, hits[action, shown])
                self.assertTrue(any(REFUSAL in w for w in draw(app).said) or REFUSAL in str(app.toast),
                                "%s, %s: %s %s was refused and the screen doesn't say so"
                                % (look, scene[0], action, shown))
        self.assertGreater(taps, 350)

    def test_every_button_answers_on_the_look_like_snapmakers(self):
        self.check("enhanced")

    def test_every_button_answers_on_a_look_of_its_own(self):
        self.check("glass")


if __name__ == "__main__":
    unittest.main()
