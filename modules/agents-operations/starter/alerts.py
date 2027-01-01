"""Your alerts: rules over the agent's traces (traces.jsonl, which ops.py writes), posted to a
webhook when one starts firing and again when it stops.

Try it (Task 4), in two terminals:

    uv run python work/agents-operations/alerts.py listen            # a webhook that prints
    uv run python work/agents-operations/alerts.py replay            # sample_traces.jsonl, minute by minute
    uv run python work/agents-operations/alerts.py                   # traces.jsonl, once, now
"""

import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
TRACES = HERE / "traces.jsonl"  # what ops.py writes
SAMPLE = HERE / "sample_traces.jsonl"  # an hour of made-up runs, for replay
STATE = HERE / ".cache" / "alerts_state.json"  # which rules are firing, between evaluations
WINDOW_MINUTES = 15  # each evaluation looks at the runs that ended in the last 15 minutes
MIN_RUNS = 5  # fewer runs than this in the window: too few to judge, nothing fires
RULES = {  # metric: the value above which it fires
    "p95_calls": 8,  # model calls per run, at the 95th percentile
    "cost_per_run": 0.0015,  # dollars, on average
    "loop_rate": 0.2,  # the share of runs stopped as a loop
}


# ---------------------------------------------------------------------------------------------
# Given code


def read_traces(path):
    """The spans in a traces file, as dictionaries, in the order they ended."""
    path = Path(path)
    if not path.is_file():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def percentile(values, p):
    """The p-th percentile of a list of numbers, by the nearest-rank method (module 45)."""
    ordered = sorted(values)
    rank = math.ceil(p / 100 * len(ordered))
    return ordered[max(rank, 1) - 1]


def load_state(path):
    """The rules that were firing at the last evaluation, as a set (empty the first time)."""
    path = Path(path)
    return set(json.loads(path.read_text())) if path.is_file() else set()


def save_state(path, firing_now):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(sorted(firing_now)) + "\n")


# ---------------------------------------------------------------------------------------------
# Task 4: metrics from traces, rules, and a webhook


def runs(spans):
    """Task 4: one dictionary per run: each root span (no parent), as {"trace_id", "name",
    "ticket_id", "calls", "cost", "stopped", "end"}, sorted by "end", the time it ended in
    nanoseconds. "cost" is None and "stopped" is "" when the span doesn't say."""
    raise NotImplementedError


def window(all_runs, now, minutes=WINDOW_MINUTES):
    """Task 4: the runs that ended in the `minutes` before `now` (nanoseconds), now included,
    and not after it."""
    raise NotImplementedError


def metrics(recent):
    """Task 4: {"runs", "p95_calls", "cost_per_run", "loop_rate"} for a list of runs. With no
    runs, every metric is None; cost_per_run is the mean of the costs that are known (None if
    none is)."""
    raise NotImplementedError


def firing(values, rules=RULES, min_runs=MIN_RUNS):
    """Task 4: the names of the rules that fire for these metrics, a set: each metric that is
    known and above its threshold, and none at all with fewer than min_runs runs."""
    raise NotImplementedError


def post(url, alert):
    """Task 4: POST one alert to the webhook as JSON; raise if it doesn't answer 2xx."""
    raise NotImplementedError


def evaluate(path, url, state_path, now):
    """Task 4: one evaluation at `now` (nanoseconds): the metrics of the window, the rules that
    fire, and a POST for each rule that started firing ("firing") or stopped ("resolved") since
    the last one, never again for a rule that is still firing. Gives back the alerts sent."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# From the command line (given code)


def listen(port):
    """A webhook receiver that prints each alert it gets: a stand-in for Slack or PagerDuty."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - the name http.server calls
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            print(f"ALERT {body.decode()}", flush=True)
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    print(f"Listening for alerts on http://127.0.0.1:{port}/alerts (Ctrl+C stops it)", flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


def shown(value):
    return "none" if value is None else f"{value:.4g}"


def replay(path, url, state_path):
    """Evaluate a traces file minute by minute, from its first run to its last, as a scheduler
    running evaluate() once a minute would have."""
    ends = [run["end"] for run in runs(read_traces(path))]
    if not ends:
        sys.exit(f"No runs in {path}.")
    Path(state_path).unlink(missing_ok=True)
    minute = 60 * 1_000_000_000
    now = ends[0]
    while now <= ends[-1] + minute:
        for alert in evaluate(path, url, state_path, now):
            print(f"{alert['at']}  {alert['rule']} {alert['status']} (value {shown(alert['value'])}, "
                  f"threshold {alert['threshold']}, {alert['runs']} runs)")
        now += minute


def main(args):
    load_dotenv(HERE / ".env")
    if args[:1] == ["listen"]:
        listen(int(args[1]) if len(args) > 1 else 8200)
        return
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if not url:
        sys.exit("ALERT_WEBHOOK_URL isn't set: copy .env.example to .env in work/agents-operations/.")
    if args[:1] == ["replay"]:
        replay(args[1] if len(args) > 1 else SAMPLE, url, HERE / ".cache" / "replay_state.json")
        return
    for alert in evaluate(TRACES, url, STATE, time.time_ns()):
        print(f"{alert['rule']} {alert['status']} (value {shown(alert['value'])})")


if __name__ == "__main__" and not sys.flags.interactive:
    main(sys.argv[1:])
