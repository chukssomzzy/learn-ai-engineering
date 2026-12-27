"""Prove the router earns its keep"""

import contextlib
import io
import json
import math

from _checks import (
    GATE_SECTION, SLUG, TASK13, close, committed_json, function, gate, predict_right, rel, run,
    session,
)

from course.testing import fail, work_root

OPTIONAL = True
MAKE = f"Run `uv run python work/{SLUG}/gate.py routing` (fake model running), then commit it."


def expect_comparison(got, want, what):
    if not isinstance(got, dict) or any(k not in got for k in want):
        fail(f"{what} should give back {sorted(want)}, but gave {got!r:.200}.", see=TASK13)
    for name in ("on", "off", "standard_error", "chance"):
        if not close(got[name], want[name], 0.001):
            hint = {"on": "the share of on-topic questions cited(...) with FEATURES",
                    "off": "the same share with FEATURES but no \"route\" (and no predict)",
                    "standard_error": "standard_error(off, n), given",
                    "chance": "coin_chance(len(fixed), len(broken)), given"}[name]
            fail(f"{what}'s {name} is {got[name]!r}, but it should be {want[name]}: {hint}.",
                 see=TASK13)
    if list(got["fixed"]) != want["fixed"] or list(got["broken"]) != want["broken"]:
        fail(f"{what}'s fixed and broken are {got['fixed']} and {got['broken']}, but they should "
             f"be {want['fixed']} and {want['broken']}: flips(off, on), with each question's "
             "id as the key.", see=TASK13)
    if got["verdict"] != want["verdict"]:
        fail(f"{what}'s verdict is {got['verdict']!r}, but with chance {want['chance']} it "
             f"should be {want['verdict']!r}: \"beats the noise\" only under 0.05.", see=TASK13)


def test_compare_routing():
    """compare_routing() measures cited with routing on and off, and says if it beats the noise"""
    g = gate()
    with session() as (llm, client, idx, settings):
        got = run("compare_routing(client, index, settings, predict)",
                  function(g, "compare_routing"), client, idx, settings, predict_right())
    want = {"on": 1.0, "off": 0.9375, "standard_error": round(math.sqrt(0.9375 * 0.0625 / 16), 4),
            "fixed": ["e02"], "broken": [], "chance": 1.0, "verdict": "no real change"}
    expect_comparison(got, want, "compare_routing() with a router that's always right")


def test_routing_record_is_committed():
    """routing.json is committed, and matches your router's picks"""
    g = gate()
    data = committed_json("routing.json", MAKE, TASK13)
    path = work_root() / rel("router_eval.json")
    if not path.is_file():
        fail(f"There's no {rel('router_eval.json')}: train the router first (Task 3).", see=TASK13)
    record = json.loads(path.read_text())
    with session() as (llm, client, idx, settings), contextlib.redirect_stdout(io.StringIO()):
        want = run("compare_routing(...) with your router_eval.json", function(g, "compare_routing"),
                   client, idx, settings, g.predict_from(record))
    for name in ("on", "off", "fixed", "broken", "chance", "verdict"):
        if data.get(name) != want.get(name) and not close(data.get(name), want.get(name), 0.001):
            fail(f"The committed {rel('routing.json')} says {name} is {data.get(name)!r}, but "
                 f"your gate.py gives {want.get(name)!r} with your router_eval.json. {MAKE}",
                 see=GATE_SECTION)
