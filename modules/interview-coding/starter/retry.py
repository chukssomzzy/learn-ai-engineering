"""Task 2: retry with backoff.

Sierra's reported practical round adds retries with backoff and timeouts to existing code; this
file is that code, on its own, with the model API's request pulled out as a plain callable so the
check can inject failures without a network.

Check your work with: uv run course check interview-coding
"""


class HTTPError(Exception):
    """What `fn()` raises for a failed call: `status` the HTTP status code (None for a timeout or
    a dropped connection: no status came back at all), `retry_after` the seconds the server asked
    you to wait (from a Retry-After header), or None if it didn't send one."""

    def __init__(self, status: int | None, message: str = "", retry_after: float | None = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def is_retryable(status: int | None) -> bool:
    """Worth trying again: a timeout/dropped connection (status None), 429, or any 5xx. Never a
    400 (or any other 4xx): the request itself is wrong, and a second try gets the same answer."""
    raise NotImplementedError


def backoff_delay(attempt: int, base: float, cap: float, rand) -> float:
    """Exponential backoff with full jitter: a random number between 0 and the smaller of `cap`
    and `base * 2 ** attempt` (`attempt` counts failed tries so far, from 0 for the first).
    Call `rand.uniform(low, high)`, never the random module directly: the checks pass their own
    `rand`, so they can predict exactly what you sleep."""
    raise NotImplementedError


def retry(fn, *, attempts: int, base: float, cap: float, sleep, rand):
    """Call fn() until it returns, retrying a failure it signals by raising HTTPError, up to
    `attempts` tries in total. A failure that isn't retryable (is_retryable(status) is False) is
    re-raised immediately, with no wait. A retryable failure waits before the next try: honour
    HTTPError.retry_after if it was given, otherwise backoff_delay(). Wait by calling
    sleep(seconds), never time.sleep directly. Once `attempts` tries are used up, the last error
    is re-raised, not swallowed -- and there is never a wait after the last attempt."""
    raise NotImplementedError
