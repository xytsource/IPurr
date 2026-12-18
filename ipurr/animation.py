import random


def typing_cycle(rng):
    poses = [(1, rng.randint(220, 360))]
    duration = poses[0][1]
    last_paw = rng.choice((0, 2))

    def add(pose, milliseconds):
        nonlocal duration
        poses.append((pose, milliseconds))
        duration += milliseconds

    while duration < 11000:
        for _ in range(rng.randint(4, 9)):
            if rng.random() < 0.82:
                last_paw = 2 - last_paw
            add(last_paw, rng.randint(80, 145))
            add(1, rng.randint(80, 170))
        add(1, rng.randint(300, 730))
        if rng.random() < 0.65:
            add(3, rng.randint(80, 125))
            add(1, rng.randint(180, 380))
    return tuple(poses)


class TypingAnimation:
    def __init__(self, rng=None):
        self.rng = rng if rng is not None else random.Random()
        self.cycle = typing_cycle(self.rng)
        self.index = 0
        self.remaining = float(self.cycle[0][1])
        self.last_time = None
        self.running = False

    def step(self, now, active=True):
        if not active:
            self.last_time = now
            self.running = False
            return self.cycle[self.index][0]
        if self.running and self.last_time is not None:
            elapsed = max(0.0, min(250.0, (now - self.last_time) * 1000))
            self.remaining -= elapsed
            while self.remaining <= 0.0:
                self.index += 1
                if self.index == len(self.cycle):
                    self.cycle = typing_cycle(self.rng)
                    self.index = 0
                self.remaining += self.cycle[self.index][1]
        self.last_time = now
        self.running = True
        return self.cycle[self.index][0]


SIGNATURE = "BY XYTSOURCE"
