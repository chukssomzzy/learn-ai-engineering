"""Task 3: a rate limiter.

Rate limiting is named in reports of these rounds (OpenAI-style interviews favour it, caching and
serialization over puzzles). A token bucket is the classic shape: tokens refill steadily, up to a
burst capacity, and spending one costs one.

Check your work with: uv run course check interview-coding
"""

import time


class TokenBucket:
    """A token bucket per key: each key gets its own bucket, `rate` tokens added back every
    second, up to `capacity` (the burst size a fresh key starts with, full). `clock` gives the
    current time in seconds (time.monotonic, unless a check passes its own, so it can control
    time exactly)."""

    def __init__(self, rate: float, capacity: float, clock=time.monotonic):
        self.rate = rate
        self.capacity = capacity
        self.clock = clock
        raise NotImplementedError  # set up whatever state you keep per key

    def allow(self, key, cost: float = 1) -> bool:
        """Whether `key` may spend `cost` tokens right now, refilling first for the time that's
        passed. If there are enough tokens, this call SPENDS them (tokens never go negative); if
        there aren't, the bucket is left untouched (no partial spend)."""
        raise NotImplementedError

    def wait_time(self, key, cost: float = 1) -> float:
        """How many seconds until `key` could spend `cost` tokens (0.0 if it already can right
        now). Refills first, like allow(), but never spends anything."""
        raise NotImplementedError
