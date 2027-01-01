"""Alerts"""

import json

from _checks import (METRICS, RULES, WEBHOOKS, Receiver, alerts, call, expect, sample_path,
                     scratch, short)

T0 = 1805101200 * 10**9  # 2027-03-15 09:00 UTC: the sample's first minute
MINUTE = 60 * 10**9


def task4(module, name, *args, see=METRICS, **kwargs):
    return call(module, name, *args, task="Task 4", see=see, filename="alerts.py", **kwargs)


def root(n, end_minute, calls=5, cost=0.001, stopped="", ticket="T-101"):
    start = T0 + end_minute * MINUTE - 4_000_000_000
    return {"name": "invoke_agent support-desk", "trace_id": f"{n:032x}", "span_id": f"{n:016x}",
            "parent_id": None, "kind": "INTERNAL", "start": start, "ms": 4000.0, "status": "UNSET",
            "attributes": {"desk.ticket_id": ticket, "desk.calls": calls, "desk.cost_usd": cost,
                           "desk.stopped": stopped}}


def child(n, parent):
    return {"name": "chat course-model", "trace_id": parent["trace_id"], "span_id": f"{n + 500:016x}",
            "parent_id": parent["span_id"], "kind": "CLIENT", "start": parent["start"], "ms": 900.0,
            "status": "UNSET", "attributes": {}}


def test_runs_come_from_root_spans():
    """runs() makes one run per root span, with its calls, cost, how it stopped and when it ended"""
    module = alerts()
    a, b = root(1, 10, calls=4, cost=0.00205, stopped="loop", ticket="T-113"), root(2, 7)
    no_cost = dict(root(3, 12), attributes={"desk.ticket_id": "T-109", "desk.calls": 3})
    got = task4(module, "runs", [child(1, a), a, child(2, b), b, no_cost])
    expect(isinstance(got, list) and len(got) == 3,
           f"runs() of 3 root spans and 2 child spans gave {short(got)}; expected 3 runs: only the "
           "spans with no parent (parent_id None) are runs.", see=METRICS)
    expect([r.get("trace_id") for r in got] == [b["trace_id"], a["trace_id"], no_cost["trace_id"]],
           "runs() should sort the runs by \"end\", the time each ended: start + ms, in nanoseconds "
           "(ms * 1_000_000).", see=METRICS)
    want = {"trace_id": a["trace_id"], "name": a["name"], "ticket_id": "T-113", "calls": 4,
            "cost": 0.00205, "stopped": "loop", "end": T0 + 10 * MINUTE}
    wrong = {k: got[1].get(k) for k, v in want.items() if got[1].get(k) != v}
    expect(not wrong,
           f"The run for T-113 had {short(wrong)}; expected {short({k: want[k] for k in wrong})}.",
           see=METRICS)
    expect(got[2].get("cost") is None and got[2].get("stopped") == "",
           f"A root span with no desk.cost_usd or desk.stopped gave {short(got[2])}; expected "
           "\"cost\": None and \"stopped\": \"\".", see=METRICS)


def test_window_keeps_the_last_minutes():
    """window() keeps the runs that ended in the last few minutes, up to now"""
    module = alerts()
    runs = [{"trace_id": str(m), "end": T0 + m * MINUTE} for m in (0, 5, 6, 20, 21)]
    got = task4(module, "window", runs, T0 + 20 * MINUTE, 15)
    ids = [r["trace_id"] for r in got] if isinstance(got, list) else got
    expect(ids == ["6", "20"],
           f"window() at minute 20, over 15 minutes, of runs that ended at minutes 0, 5, 6, 20 and "
           f"21 kept {ids}; expected ['6', '20']: after now minus 15 minutes, up to now included, "
           "nothing from the future.", see=METRICS)


def test_metrics():
    """metrics() gives a window's p95 calls, cost per run and loop rate"""
    module = alerts()
    runs = ([{"calls": c, "cost": 0.001, "stopped": ""} for c in (3, 4, 5, 5, 6, 4, 5, 3)]
            + [{"calls": 12, "cost": 0.004, "stopped": "loop"}, {"calls": 4, "cost": None, "stopped": "budget"}])
    got = task4(module, "metrics", runs)
    want = {"runs": 10, "p95_calls": 12, "cost_per_run": (8 * 0.001 + 0.004) / 9, "loop_rate": 0.1}
    ok = (isinstance(got, dict) and got.get("runs") == 10 and got.get("p95_calls") == 12
          and abs((got.get("cost_per_run") or 0) - want["cost_per_run"]) < 1e-12
          and abs((got.get("loop_rate") or 0) - 0.1) < 1e-12)
    expect(ok,
           f"metrics() of 10 runs gave {short(got)}; expected {short(want)}: p95 of the calls with "
           "the given percentile(), the mean of the costs that are known (9 of them), and the share "
           "of runs stopped as \"loop\" (a budget stop isn't a loop).", see=METRICS)
    empty = task4(module, "metrics", [])
    expect(empty == {"runs": 0, "p95_calls": None, "cost_per_run": None, "loop_rate": None},
           f"metrics([]) gave {short(empty)}; with no runs every metric is None (and runs 0).",
           see=METRICS)


def test_firing():
    """firing() names the rules above their threshold, once there are enough runs to judge"""
    module = alerts()
    rules = {"p95_calls": 8, "cost_per_run": 0.002, "loop_rate": 0.2}
    cases = [
        ({"runs": 15, "p95_calls": 11, "cost_per_run": 0.0021, "loop_rate": 0.2}, {"p95_calls", "cost_per_run"},
         "p95 11 > 8 and cost 0.0021 > 0.002; a loop rate of exactly 0.2 isn't above 0.2"),
        ({"runs": 4, "p95_calls": 11, "cost_per_run": 0.0021, "loop_rate": 0.5}, set(),
         "only 4 runs, fewer than min_runs 5"),
        ({"runs": 15, "p95_calls": 6, "cost_per_run": None, "loop_rate": 0.0}, set(),
         "no cost known (None)"),
    ]
    for values, want, what in cases:
        got = task4(module, "firing", values, rules, 5, see=RULES)
        expect(set(got or ()) == want,
               f"firing({values}) gave {got!r}; expected {want or 'set()'}: {what}.", see=RULES)


def test_post_sends_json_to_the_webhook():
    """post() sends an alert to the webhook as JSON, and raises when the webhook refuses it"""
    module = alerts()
    alert = {"rule": "loop_rate", "status": "firing", "value": 0.33, "threshold": 0.2, "runs": 15,
             "at": "2027-03-15T09:30:00+00:00"}
    with Receiver() as receiver:
        task4(module, "post", receiver.url, alert, see=WEBHOOKS)
    expect(receiver.bodies == [alert],
           f"The webhook got {short(receiver.raw)}; expected one POST with the alert as a JSON body "
           "(httpx.post(url, json=alert)).", see=WEBHOOKS)
    with Receiver(status=500) as receiver:
        func = module.post
        try:
            func(receiver.url, alert)
            raised = False
        except NotImplementedError:
            raise
        except Exception:  # noqa: BLE001 - any error will do
            raised = True
    expect(raised,
           "The webhook answered 500 and post() said nothing: an alert that never arrived must not "
           "pass in silence. Call response.raise_for_status().", see=WEBHOOKS)


def test_evaluate_alerts_once_per_change():
    """evaluate() posts a rule when it starts firing and when it resolves, never twice in a row"""
    module = alerts()
    state = scratch("a3-alerts-") / "state.json"
    timeline = [
        (3, [], "minute 3: a loop rate of 1/3, but only 3 runs"),
        (30, [("loop_rate", "firing")], "minute 30: 5 of the last 15 runs looped"),
        (35, [], "minute 35: loop_rate is still firing (already posted)"),
        (50, [("loop_rate", "resolved"), ("cost_per_run", "firing"), ("p95_calls", "firing")],
         "minute 50: the loops are over, and runs got long and dear"),
        (65, [("cost_per_run", "resolved")], "minute 65: cost back under $0.0015"),
        (75, [("p95_calls", "resolved")], "minute 75: all quiet"),
    ]
    with Receiver() as receiver:
        for minute, want, what in timeline:
            before = len(receiver.bodies)
            sent = task4(module, "evaluate", sample_path(), receiver.url, state, T0 + minute * MINUTE,
                         see=RULES)
            got = sorted((b.get("rule"), b.get("status")) for b in receiver.bodies[before:])
            expect(got == sorted(want),
                   f"At {what}, the webhook got {got or 'nothing'}; expected {sorted(want) or 'nothing'}. "
                   "Post a rule only when it changes: firing now and not before (load_state()), or "
                   "before and not now (\"resolved\"); then save_state().", see=RULES)
            expect(isinstance(sent, list) and len(sent) == len(want),
                   f"evaluate() gave back {short(sent)}; give back the list of alerts it sent.",
                   see=RULES)
            for body in receiver.bodies[before:]:
                keys = {"rule", "status", "value", "threshold", "runs", "at"}
                expect(keys <= set(body) and body["threshold"] == module.RULES[body["rule"]]
                       and body["runs"] == 15 and str(body["at"]).startswith("2027-03-15T"),
                       f"An alert's body was {short(body)}; it needs {sorted(keys)}: the rule, "
                       "\"firing\" or \"resolved\", the metric's value, the threshold, the runs in the "
                       "window, and when (ISO 8601, from now).", see=WEBHOOKS)
    saved = json.loads(state.read_text()) if state.is_file() else None
    expect(saved == [], f"At the end the state file holds {saved!r}; expected [] (nothing firing).",
           see=RULES)
