import random
import unittest
from ipurr.humor import IDLE, REACTIONS, MascotHumor, mascot_metrics


class HumorTests(unittest.TestCase):
    def make(self, demo=False, enabled=True):
        return MascotHumor(random.Random(22), demo, enabled)

    def test_mascot_layout_preserves_space(self):
        for scale in (1, 1.25, 1.5, 2, 3):
            px = lambda value: round(value * scale)
            for height in (380, 465, 720):
                size, stage, allowed = mascot_metrics(px(height), True, px)
                self.assertEqual(size, px(141))
                self.assertTrue(allowed)
                self.assertGreaterEqual(stage - size, px(52))
                self.assertGreaterEqual(px(height) - stage, px(178))
            size, stage, allowed = mascot_metrics(px(280), True, px)
            self.assertFalse(allowed)
            self.assertLess(stage, px(141))
            self.assertEqual(stage, size)
            self.assertFalse(mascot_metrics(px(465), False, px)[2])

    def test_idle_shuffle_no_repeat(self):
        mascot = self.make()
        previous = None
        for _ in range(4):
            lines = [mascot.speak() for _ in IDLE]
            self.assertEqual(set(lines), set(IDLE))
            self.assertNotEqual(lines[0], previous)
            previous = lines[-1]

    def test_bilingual_short_lines_and_action_sets(self):
        for key, choices in REACTIONS.items():
            self.assertGreaterEqual(len(choices), 2)
            mascot = self.make()
            for _ in choices:
                self.assertIn(mascot.speak(key), choices)
        for line in (*IDLE, *(line for lines in REACTIONS.values() for line in lines)):
            self.assertTrue(line.es.strip() and line.en.strip())
            self.assertNotEqual(line.es, line.en)
            self.assertLessEqual(max(len(line.es), len(line.en)), 52)
            self.assertEqual(line.text("es"), line.es)
            self.assertEqual(line.text("en"), line.en)

    def test_disabled_never_speaks(self):
        mascot = self.make()
        mascot.speak()
        mascot.set_enabled(False)
        self.assertIsNone(mascot.line)
        self.assertIsNone(mascot.speak())
        self.assertIsNone(mascot.speak("saved"))
        for i in range(400):
            self.assertIsNone(mascot.step(i * .25))
        mascot.set_enabled(True)
        self.assertIsNotNone(mascot.speak())

    def test_demo_faster_than_normal(self):
        self.assertTrue(7 <= self.make(demo=True).idle_delay() <= 12)
        self.assertTrue(27 <= self.make().idle_delay() <= 50)

    def test_automatic_and_expiration(self):
        mascot = self.make(demo=True)
        mascot.step(0)
        for i in range(1, 145):
            result = mascot.step(i * .1)
            if result:
                break
        self.assertIn(result, IDLE)
        for j in range(1, 48):
            result = mascot.step((i + j) * .1)
        self.assertIsNone(result)
        self.assertIsNone(mascot.line)

    def test_minimized_or_modal_pauses_timer(self):
        mascot = self.make(demo=True)
        mascot.step(0)
        mascot.step(.1)
        remaining = mascot.until_idle
        self.assertIsNone(mascot.step(100, active=False))
        self.assertIsNone(mascot.step(1000, active=False))
        mascot.step(1001, active=True)
        self.assertEqual(mascot.until_idle, remaining)
        line = mascot.speak("saved")
        self.assertIsNone(mascot.step(1002, active=False))
        self.assertEqual(mascot.step(3000, active=True), line)
        self.assertEqual(mascot.remaining, 4.5)

    def test_busy_suppresses_automatic_comment(self):
        mascot = self.make(demo=True)
        for i in range(70):
            self.assertIsNone(mascot.step(i * .25, busy=True))
        self.assertIsNone(mascot.line)
        line = mascot.speak("moved")
        self.assertEqual(mascot.step(17.5, busy=True), line)

    def test_action_takes_precedence_over_idle(self):
        mascot = self.make()
        old = mascot.speak()
        new = mascot.speak("deleted")
        self.assertNotEqual(old, new)
        self.assertIn(new, REACTIONS["deleted"])
        self.assertEqual(mascot.remaining, 4.5)
        self.assertIsNone(mascot.speak("not_a_status"))
        self.assertEqual(mascot.line, new)


SIGNATURE = "BY XYTSOURCE"
