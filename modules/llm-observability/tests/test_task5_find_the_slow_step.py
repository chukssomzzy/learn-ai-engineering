"""Find the slow step"""

import json
import tempfile
from pathlib import Path

from _checks import (CHAT_SPAN, EMBED_SPAN, PERCENTILES, TASK5, expect, observe, run, script, short,
                     traced_run)

DELAY = 0.25  # seconds: far slower than any other step, even on a busy computer


def traces_with(module, **slow):
    """Ask all ten QUESTIONS with one step made slow by the fake; the spans your code wrote."""
    path = Path(tempfile.mkdtemp(prefix="obs-slow-")) / "traces.jsonl"
    traced_run(module, module.QUESTIONS, fake_script=script(**slow), traces=path, task="Task 5",
               see=TASK5)
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_percentile_by_nearest_rank():
    """percentile() picks the nearest-rank value"""
    module = observe()
    values = [12.0, 3.0, 7.0, 40.0, 5.0, 9.0, 8.0, 6.0, 11.0, 4.0]
    for p, want in ((50, 7.0), (95, 40.0), (90, 12.0), (10, 3.0), (100, 40.0)):
        got = run(module, "percentile", values, p, task="Task 5", see=TASK5)
        expect(got == want,
               f"percentile({values}, {p}) should be {want} (sort them; the value at position "
               f"ceil({p} / 100 * {len(values)}), counting from 1), but gave {short(got)}.",
               see=PERCENTILES)
    expect(run(module, "percentile", [5.0], 50, task="Task 5", see=TASK5) == 5.0,
           "percentile() of a single value is that value.", see=PERCENTILES)
    expect(values == [12.0, 3.0, 7.0, 40.0, 5.0, 9.0, 8.0, 6.0, 11.0, 4.0],
           "percentile() changed the list it was given: use sorted(values), which makes a new "
           "list, not values.sort().", see=PERCENTILES)


def test_step_times_from_the_trace():
    """step_times() groups the ask spans' children's times by step"""
    module = observe()
    spans = traces_with(module)
    times = run(module, "step_times", spans, task="Task 5", see=TASK5)
    expect(isinstance(times, dict) and set(times) == {EMBED_SPAN, "retrieve", CHAT_SPAN},
           f"For the ten QUESTIONS, step_times() should have three steps, {EMBED_SPAN!r}, "
           f"'retrieve' and {CHAT_SPAN!r} (the spans whose parent is an ask span), but it has "
           f"{short(list(times) if isinstance(times, dict) else times)}.", see=PERCENTILES)
    counts = {name: len(values) for name, values in times.items()}
    expect(counts == {EMBED_SPAN: 10, "retrieve": 10, CHAT_SPAN: 8},
           f"Ten questions should give 10 embedding and 10 retrieve times, and 8 chat times (two "
           f"questions say \"I don't know\" without the model); step_times() has {counts}.",
           see=PERCENTILES)
    chats = [s["ms"] for s in spans if s["name"] == CHAT_SPAN]
    expect(sorted(times[CHAT_SPAN]) == sorted(chats),
           "step_times() should list each span's \"ms\" as it is in the file.", see=PERCENTILES)


def test_the_slowest_step_comes_from_the_data():
    """slowest_step() finds the slow step, whichever step it is"""
    module = observe()
    for slow, want in (({"chat_delay": DELAY}, CHAT_SPAN), ({"embed_delay": DELAY}, EMBED_SPAN)):
        spans = traces_with(module, **slow)
        got = run(module, "slowest_step", spans, task="Task 5", see=TASK5)
        expect(got == want,
               f"This time the fake model made {want!r} slow ({DELAY * 1000:.0f} ms more on every "
               f"call), but slowest_step() said {short(got)}. Compute every step's p50 from "
               "step_times() and give back the name with the highest: max(times, key=...). A name "
               "written in by hand is right only until something else gets slow.",
               see=PERCENTILES)


def test_the_slowest_step_goes_by_the_p50():
    """slowest_step() compares p50s, so one slow call doesn't make a step the slowest"""
    module = observe()
    times = {CHAT_SPAN: [50.0] * 5, EMBED_SPAN: [10.0, 10.0, 10.0, 10.0, 1000.0],
             "retrieve": [1.0] * 5}
    spans = []
    for n in range(5):
        trace_id, root = f"{n + 1:032x}", f"{n + 1:016x}"
        spans.append({"name": "ask", "trace_id": trace_id, "span_id": root, "parent_id": None,
                      "kind": "INTERNAL", "start": n, "ms": 70.0, "status": "UNSET",
                      "attributes": {}})
        for i, (name, ms) in enumerate(times.items()):
            spans.append({"name": name, "trace_id": trace_id, "span_id": f"{n + 1:08x}{i + 1:08x}",
                          "parent_id": root, "kind": "INTERNAL", "start": n, "ms": ms[n],
                          "status": "UNSET", "attributes": {}})
    got = run(module, "slowest_step", spans, task="Task 5", see=TASK5)
    expect(got == CHAT_SPAN,
           f"Here {CHAT_SPAN!r} takes 50 ms every time, and {EMBED_SPAN!r} 10 ms, except once, "
           f"1000 ms: its mean is higher, but its p50 is 10. slowest_step() said {short(got)}; it "
           "should go by each step's p50 (percentile(times[name], 50)), so that one slow call "
           "doesn't hide which step is slow every time.", see=PERCENTILES)
