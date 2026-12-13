"""Measure what it saves"""

from _checks import SAVES, call_pure, solution

from course.testing import fail

OPTIONAL = True

USAGES = [
    {"prompt_tokens": 1500, "prompt_tokens_details": {"cached_tokens": 0}},
    {"prompt_tokens": 1700, "prompt_tokens_details": {"cached_tokens": 1408}},
    {"prompt_tokens": 1900, "prompt_tokens_details": {"cached_tokens": 1664}},
    {"prompt_tokens": 400},  # a provider that doesn't report it: counts as nothing cached
]


def test_saving():
    """saving() works out the dollars caching saved, at the prices it's given"""
    module = solution()
    cases = [
        ((USAGES, 0.40, 0.04), (1408 + 1664) * 0.36 / 1_000_000),
        ((USAGES, 2.00, 0.50), (1408 + 1664) * 1.50 / 1_000_000),
        ((USAGES[:1], 0.40, 0.04), 0.0),
        (([], 0.40, 0.04), 0.0),
    ]
    for args, want in cases:
        shown = f"<{len(args[0])} usages>, {args[1]}, {args[2]}"
        got = call_pure(module, "saving", *args, shown=shown)
        if not isinstance(got, (int, float)) or isinstance(got, bool):
            fail(f"saving({shown}) gave back {got!r:.100}. Give back the dollars saved, a number.",
                 see=SAVES)
        if abs(got - want) > 1e-12:
            hint = ""
            if abs(got - want * 1_000_000) < 1e-6:
                hint = " Prices are per MILLION tokens: divide by 1_000_000."
            elif abs(got - (1408 + 1664) * args[1] / 1_000_000) < 1e-12:
                hint = (" Cached tokens aren't free: each one still costs cached_price. The saving "
                        "per token is price - cached_price.")
            fail(f"saving({shown}) gave back {got!r}, but it should be about {want:.8f}.{hint} Add "
                 "up cached_tokens(usage) over the usages (None counts as 0), then multiply by "
                 "(price - cached_price) / 1_000_000.", see=SAVES)
