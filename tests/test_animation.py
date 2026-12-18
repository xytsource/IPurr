import random
import unittest
from ipurr.animation import TypingAnimation, typing_cycle


class AnimationTests(unittest.TestCase):
    def test_long_varied_cycles(self):
        for seed in range(20):
            cycle = typing_cycle(random.Random(seed))
            self.assertGreaterEqual(sum(duration for _, duration in cycle), 11000)
            self.assertLess(sum(duration for _, duration in cycle), 16000)
            self.assertTrue({0, 1, 2} <= {pose for pose, _ in cycle})
            self.assertTrue(any(pose == 1 and duration >= 300 for pose, duration in cycle))
            self.assertGreater(len(set(duration for _, duration in cycle)), 10)

    def test_pause_resume_keeps_current_pose(self):
        animation = TypingAnimation(random.Random(7))
        animation.step(0)
        animation.step(0.160)
        before = (animation.index, animation.remaining)
        animation.step(50, active=False)
        animation.step(150, active=False)
        animation.step(151, active=True)
        self.assertEqual((animation.index, animation.remaining), before)

    def test_cycles_regenerate(self):
        animation = TypingAnimation(random.Random(11))
        initial = animation.cycle
        for index in range(250):
            animation.step(index * 0.08)
        self.assertNotEqual(animation.cycle, initial)

    def test_large_time_gap_does_not_skip_whole_cycle(self):
        animation = TypingAnimation(random.Random(11))
        animation.step(0)
        animation.step(120)
        self.assertLessEqual(animation.index, 3)
