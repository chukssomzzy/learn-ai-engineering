"""A rate limiter"""

import random

from _checks import TASK3, ManualClock, solution

from course.testing import call, expect, get_function


def _bucket(rate, capacity):
    TokenBucket = get_function(solution("ratelimiter.py"), "TokenBucket")
    clock = ManualClock()
    return call(TokenBucket, rate, capacity, clock=clock), clock


def test_a_fresh_key_starts_with_the_full_capacity():
    """a key that's never been seen before starts with capacity tokens, a full burst"""
    bucket, _ = _bucket(rate=1, capacity=5)
    got = call(bucket.allow, "k", 5)
    expect(got is True, f"allow('k', 5) on a fresh TokenBucket(rate=1, capacity=5) gave {got!r}, "
           "but a key that's never spent anything should start with the full capacity "
           "available, so spending all 5 at once should succeed.", see=TASK3)


def test_allow_spends_tokens_and_a_second_call_can_then_fail():
    """allow() actually spends the tokens it allows, so a bucket can run dry"""
    bucket, _ = _bucket(rate=1, capacity=5)
    call(bucket.allow, "k", 5)
    got = call(bucket.allow, "k", 1)
    expect(got is False, f"After spending all 5 tokens, allow('k', 1) gave {got!r}, but there "
           "shouldn't be anything left to spend yet (no time has passed).", see=TASK3)


def test_allow_never_partially_spends_on_a_refusal():
    """a refused allow() leaves the bucket exactly as it was"""
    bucket, clock = _bucket(rate=1, capacity=5)
    call(bucket.allow, "k", 3)  # 2 left
    refused = call(bucket.allow, "k", 10)
    expect(refused is False, "allow('k', 10) with only 2 tokens left should be refused.",
           see=TASK3)
    got = call(bucket.allow, "k", 2)
    expect(got is True, f"After a refused allow('k', 10), allow('k', 2) gave {got!r}: the "
           "refused call shouldn't have spent anything, so the 2 tokens that were already "
           "there should still be spendable.", see=TASK3)


def test_fractional_refill():
    """refill is exact fractional math (elapsed * rate), never rounded down to the next token"""
    bucket, clock = _bucket(rate=0.4, capacity=5)
    call(bucket.allow, "k", 5)  # empty it
    clock.advance(1)  # refills 0.4 tokens -- not a whole token, but not zero either
    got = call(bucket.allow, "k", 0.3)
    expect(got is True, "After 1 second at rate=0.4, 0.4 tokens should have refilled, which is "
           "enough to spend 0.3 -- but not if refill gets rounded down to a whole token first.",
           see=TASK3)
    refused = call(bucket.allow, "k", 0.2)
    expect(refused is False, "After spending 0.3 of the 0.4 refilled tokens, only 0.1 is left: "
           "0.2 should be refused.", see=TASK3)


def test_refill_never_exceeds_capacity():
    """a long idle period refills a key up to capacity, never beyond it.

    Even after a second long idle period on a key that's already been touched once."""
    bucket, clock = _bucket(rate=2, capacity=5)
    clock.advance(1000)
    call(bucket.allow, "k", 1)  # touch the key once, so it has its own last-refill timestamp
    clock.advance(1000)  # would be 2000 more tokens at rate=2, far past capacity, if uncapped
    got = call(bucket.allow, "k", 5)
    expect(got is True, "A key that's been idle a long time should have refilled to its full "
           "capacity.", see=TASK3)
    over = call(bucket.allow, "k", 0.01)
    expect(over is False, "allow('k', 0.01) right after spending the full capacity should "
           "fail: refill never goes above capacity, how ever long the wait.", see=TASK3)


def test_wait_time_is_0_when_you_can_already_spend():
    """wait_time() is 0.0 when there's already enough"""
    bucket, _ = _bucket(rate=1, capacity=5)
    got = call(bucket.wait_time, "k", 3)
    expect(got == 0.0, f"wait_time('k', 3) on a fresh, full bucket gave {got!r}, but there's "
           "already enough: it should be 0.0.", see=TASK3)


def test_wait_time_matches_the_refill_rate():
    """wait_time() says exactly how long the shortfall takes to refill"""
    bucket, _ = _bucket(rate=2, capacity=5)
    call(bucket.allow, "k", 5)  # empty it
    got = call(bucket.wait_time, "k", 3)
    expect(got == 1.5, f"wait_time('k', 3) on an empty TokenBucket(rate=2, ...) gave {got!r}, "
           "but making up a shortfall of 3 tokens at 2 tokens/second should take 1.5 seconds.",
           see=TASK3)


def test_wait_time_never_spends_anything():
    """calling wait_time() doesn't itself cost any tokens"""
    bucket, _ = _bucket(rate=1, capacity=5)
    call(bucket.wait_time, "k", 5)
    call(bucket.wait_time, "k", 5)
    got = call(bucket.allow, "k", 5)
    expect(got is True, "After calling wait_time() twice, allow('k', 5) on a fresh bucket "
           f"gave {got!r}: wait_time() must never spend tokens, only report.", see=TASK3)


def test_each_key_has_its_own_independent_bucket():
    """two different keys don't share tokens"""
    bucket, _ = _bucket(rate=1, capacity=5)
    call(bucket.allow, "a", 5)
    got_a = call(bucket.allow, "a", 1)
    got_b = call(bucket.allow, "b", 5)
    expect(got_a is False, "Key 'a' spent its 5 tokens, so a 6th should be refused.", see=TASK3)
    expect(got_b is True, f"allow('b', 5) gave {got_b!r}, but key 'b' has never spent anything "
           "and should have its own, separate, full bucket.", see=TASK3)


def test_a_shadow_balance_tracks_allow_and_wait_time_over_many_random_calls():
    """a balance kept alongside random calls never goes negative, and wait_time() matches it.

    A fuzzed version of what test_fractional_refill and test_refill_never_exceeds_capacity
    already check with fixed numbers."""
    rng = random.Random(20261230)
    rate, capacity = 3, 10
    bucket, clock = _bucket(rate=rate, capacity=capacity)
    shadow = capacity
    for _ in range(200):
        if rng.random() < 0.5:
            elapsed = rng.uniform(0, 2)
            clock.advance(elapsed)
            shadow = min(capacity, shadow + elapsed * rate)
        cost = rng.uniform(0.1, 4)
        allowed = call(bucket.allow, "k", cost)
        expect(allowed == (cost <= shadow + 1e-9), f"allow('k', {cost}) gave {allowed!r}, but "
               f"the balance tracked alongside it is {shadow}, so that's "
               f"{'enough' if cost <= shadow + 1e-9 else 'not enough'}.", see=TASK3)
        if allowed:
            shadow -= cost
        expect(shadow >= -1e-9, f"The tracked balance went negative ({shadow}), which means "
               "allow() let a call spend more than the bucket actually had.", see=TASK3)
        wait = call(bucket.wait_time, "k", cost)
        want_wait = max(0.0, (cost - shadow) / rate)
        expect(abs(wait - want_wait) < 1e-6, f"wait_time('k', {cost}) gave {wait!r}, but with "
               f"{shadow} tokens left at rate={rate} it should be {want_wait!r}.", see=TASK3)
