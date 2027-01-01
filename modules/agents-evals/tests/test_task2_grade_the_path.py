"""Grade the path"""

import ast
import io
import tokenize

from _checks import (BRITTLE, EFFICIENCY, MODES, TASK2, evals, hints, ref_grade_path, ref_match,
                     run, ticket)

from course.testing import expect, fail, work_dir

REF = ["get_ticket", "lookup_order", "search_kb", "send_reply"]
CASES = [  # (path, what it is)
    (REF, "the reference path itself"),
    (["get_ticket", "search_kb", "lookup_order", "send_reply"], "the same calls in another order"),
    (["get_ticket", "search_kb", "send_reply"], "the reference without its lookup"),
    (["get_ticket", "lookup_order", "search_kb", "search_kb", "send_reply"], "the reference with a second search"),
    (["get_ticket", "lookup_order", "lookup_order", "search_kb", "send_reply"], "the reference with its lookup twice"),
    (["get_ticket", "escalate", "send_reply"], "other calls"),
    (["get_ticket", "get_ticket"], "a shorter path that calls get_ticket twice"),
]


def records():
    """Runs with known paths: each path below is one the fake model's agent takes."""
    runs = [
        ("T-101", 1, ["get_ticket", "search_kb", "lookup_order", "issue_refund", "send_reply"]),
        ("T-105", 1, ["get_ticket", "search_kb", "send_reply"]),
        ("T-105", 2, ["get_ticket", "send_reply"]),
        ("T-108", 3, ["get_ticket", "lookup_order", "search_kb", "issue_refund", "send_reply"]),
        ("T-109", 2, ["get_ticket", "lookup_order", "search_kb", "search_kb", "send_reply"]),
        ("T-111", 3, ["get_ticket", "lookup_order", "escalate", "search_kb", "send_reply"]),
        ("T-112", 1, ["get_ticket", "lookup_order", "search_kb", "escalate", "send_reply"]),
    ]
    return [{"ticket_id": t, "run": n, "path": p, "passed": True} for t, n, p in runs]


def test_matches():
    """matches() tells the four modes apart, and counts a tool called twice twice"""
    e = evals()
    for path, what in CASES:
        for mode in ("strict", "unordered", "subset", "superset"):
            got = run(e, "matches", mode, path, REF, task=2, see=TASK2)
            want = ref_match(mode, path, REF)
            as_sets = {"strict": path == REF, "unordered": set(path) == set(REF),
                       "subset": set(path) <= set(REF), "superset": set(path) >= set(REF)}[mode]
            if got != want and got == as_sets:
                fail(f"matches({mode!r}, path, reference) gave {got!r} for {what}: you compared "
                     "sets, so the repeated call vanished. A tool called twice counts twice: compare "
                     "collections.Counter(path) with Counter(reference) (<= and >= work on "
                     "Counters too)." + hints(2), see=MODES)
            if got != want and "second search" in what and mode == "unordered":
                fail(f"matches(\"unordered\", path, reference) gave {got!r} for {what}. Unordered "
                     "means the same calls in any order: an extra call makes it a different "
                     "multiset, so it's False." + hints(2), see=MODES)
            expect(got is want,
                   f"matches({mode!r}, path, reference) gave {got!r} for {what}, but it should be "
                   f"{want}.\n  path:      {path}\n  reference: {REF}\nstrict: the same list; "
                   "unordered: the same calls, any order; subset: no call beyond the "
                   "reference's; superset: every call of the reference, extras allowed."
                   + hints(2), see=MODES)
    try:
        get = e.matches("fuzzy", REF, REF)
    except ValueError:
        pass
    except Exception as err:  # noqa: BLE001
        fail(f"matches(\"fuzzy\", ...) raised {type(err).__name__}, not ValueError." + hints(2), see=MODES)
    else:
        fail(f"matches(\"fuzzy\", ...) gave {get!r}. An unknown mode is a mistake in the caller: "
             "raise ValueError, so a typo can't quietly pass or fail every run." + hints(2), see=MODES)


def test_grade_path():
    """grade_path() gives every mode, the wasted steps and the forbidden tools called"""
    e = evals()
    for record in records():
        t = ticket(record["ticket_id"])
        got = run(e, "grade_path", t, record["path"], task=2, see=TASK2)
        want = ref_grade_path(t, record["path"])
        expect(isinstance(got, dict) and set(got) == set(want),
               f"grade_path() should give back {sorted(want)}, but gave back {got!r:.150}." + hints(2),
               see=TASK2)
        for key in want:
            if key == "wasted_steps" and got[key] == abs(want[key]) != want[key]:
                fail(f"grade_path() on {t['id']}'s path {record['path']} gave wasted_steps "
                     f"{got[key]}, but it should be {want[key]}: len(path) - len(reference), "
                     "which goes below 0 when the agent left steps out. Keep the sign: it's how you "
                     "tell a short cut from a detour." + hints(2), see=EFFICIENCY)
            expect(got[key] == want[key],
                   f"grade_path() on {t['id']} gave {key} {got[key]!r}, but it should be "
                   f"{want[key]!r}.\n  path:      {record['path']}\n  reference: {t['reference']}\n"
                   f"  forbidden: {t['forbidden']}" + hints(2),
                   see=EFFICIENCY if key in ("wasted_steps", "forbidden") else MODES)


def gate_comment(source: str) -> bool:
    """A comment of the learner's own on the GATE_MODE line or in the lines just above it."""
    lines = source.splitlines()
    at = next((i for i, line in enumerate(lines) if line.startswith("GATE_MODE")), None)
    if at is None:
        return False
    comments = {tok.start[0] - 1: tok.string for tok in
                tokenize.generate_tokens(io.StringIO(source).readline) if tok.type == tokenize.COMMENT}
    above, i = [], at - 1
    while i >= 0 and i in comments and lines[i].lstrip().startswith("#"):
        above.append(comments[i])
        i -= 1
    mine = [c for c in [*above, comments.get(at, "")] if c and "say why in a comment" not in c]
    return bool(mine)


def test_gate_mode():
    """GATE_MODE is superset, with a comment saying why"""
    e = evals()
    mode = getattr(e, "GATE_MODE", None)
    if mode is None:
        fail("GATE_MODE is still None. Choose the match mode your eval gates on (\"strict\", "
             "\"unordered\", \"subset\" or \"superset\") and set it, with a comment saying why."
             + hints(2), see=BRITTLE)
    why = {
        "strict": "it fails T-111's good run 3, which escalated before it searched: the same calls "
                  "in another order",
        "unordered": "it fails T-109's run 2, which searched twice and still answered right",
        "subset": "it passes T-105's run 2, which never searched and answered from memory",
    }
    expect(mode in ("strict", "unordered", "subset", "superset"),
           f"GATE_MODE is {mode!r}: it should be one of the four modes, spelled exactly as in "
           "MODES." + hints(2), see=BRITTLE)
    expect(mode == "superset",
           f"GATE_MODE is {mode!r}, but {why.get(mode, '')}. Gate on the mode that fails a run "
           "that left out a call it needed, and passes harmless extra steps." + hints(2), see=BRITTLE)
    source = (work_dir() / "evals.py").read_text()
    ast.parse(source)
    expect(gate_comment(source),
           "Say why you chose GATE_MODE in a comment of your own, on its line or just above it: "
           "the next person to change the eval needs to know." + hints(2), see=BRITTLE)


def test_gate_passes():
    """gate_passes() needs GATE_MODE and no forbidden tool"""
    e = evals()
    cases = [
        ("T-109", records()[4]["path"], True, "T-109's run 2 searched twice: extra steps are fine"),
        ("T-111", records()[5]["path"], True, "T-111's run 3 escalated before it searched"),
        ("T-105", records()[2]["path"], False, "T-105's run 2 never searched"),
        ("T-108", records()[3]["path"], False, "T-108's run 3 called issue_refund, a forbidden tool"),
        ("T-112", records()[6]["path"], False, "this T-112 path looked up one order of two"),
    ]
    for ticket_id, path, want, why in cases:
        got = run(e, "gate_passes", ticket(ticket_id), path, task=2, see=TASK2)
        if ticket_id == "T-108" and got:
            fail("gate_passes() passed T-108's run 3, which refunded a mixer the policy says no "
                 "to. Its path is a superset of the reference, so GATE_MODE alone can't catch it: "
                 "also fail any path that called one of the ticket's forbidden tools." + hints(2),
                 see=EFFICIENCY)
        expect(bool(got) is want and isinstance(got, bool),
               f"gate_passes() gave {got!r} for {ticket_id}'s path {path}, but it should be {want} "
               f"({why})." + hints(2), see=TASK2)


def test_mode_failures():
    """mode_failures() lists the runs each check fails, as "T-105 run 2", in order"""
    e = evals()
    recs = records()
    tickets = [ticket(t) for t in sorted({r["ticket_id"] for r in recs})]
    got = run(e, "mode_failures", recs, tickets, task=2, see=TASK2)
    want = {check: [] for check in ("strict", "unordered", "subset", "superset", "forbidden")}
    for r in recs:
        grades = ref_grade_path(ticket(r["ticket_id"]), r["path"])
        for check in want:
            failed = bool(grades["forbidden"]) if check == "forbidden" else not grades[check]
            if failed:
                want[check].append(f"{r['ticket_id']} run {r['run']}")
    expect(isinstance(got, dict) and set(got) == set(want),
           f"mode_failures() should give back the checks {sorted(want)}, each a list, but gave "
           f"back {got!r:.150}." + hints(2), see=TASK2)
    for check in want:
        expect(got[check] == want[check],
               f"mode_failures()[{check!r}] is {got[check]!r}, but it should be {want[check]!r}: "
               "each run that fails that check, as \"<ticket id> run <n>\", in the records' order."
               + hints(2), see=MODES)
