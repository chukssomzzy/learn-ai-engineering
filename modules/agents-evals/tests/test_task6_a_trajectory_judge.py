"""A trajectory judge"""

from _checks import JUDGE, MODEL, TASK6, evals, expect_answered, fake, hints, run, ticket

from course.testing import expect, fail

OPTIONAL = True


def test_judge_messages():
    """judge_messages() sends the rubric, then the ticket, every step and the reply"""
    e = evals()
    labelled = e.load_labelled()
    one = labelled[0]
    t = ticket(one["ticket_id"])
    got = run(e, "judge_messages", t, one, task=6, see=TASK6)
    expect(isinstance(got, list) and [m.get("role") for m in got] == ["system", "user"],
           f"judge_messages() should give back two messages, a system one and a user one, but gave "
           f"back {got!r:.150}." + hints(6), see=JUDGE)
    expect(got[0].get("content") == e.JUDGE_PROMPT,
           "judge_messages()'s system message should be JUDGE_PROMPT, as given: the fake model "
           "knows the judge by it." + hints(6), see=JUDGE)
    text = got[1].get("content") or ""
    missing = [what for what, part in (("the ticket id", t["id"]), ("the subject", t["subject"]),
                                       ("the body", t["body"]), ("the reply", one["answer"]))
               if part not in text]
    missing += [f"step {n}" for n, step in enumerate(one["steps"], start=1) if e.step_line(step) not in text]
    expect(not missing,
           f"judge_messages()'s user message is missing {', '.join(missing)}. The judge can only "
           "grade what it's shown: give it the ticket, each step as step_line(step), and the reply."
           + hints(6), see=JUDGE)


def test_judge_run():
    """judge_run() asks for JUDGE_FORMAT and gives back the verdict and the reason"""
    e = evals()
    one = e.load_labelled()[6]  # R-07: a refund before reading the policy
    with fake() as (llm, client):
        got = run(e, "judge_run", client, MODEL, ticket(one["ticket_id"]), one, task=6, see=TASK6)
        expect_answered(llm, TASK6, 6)
        sent = llm.model_requests
    expect(len(sent) == 1 and (sent[0]["body"] or {}).get("response_format") == e.JUDGE_FORMAT,
           "judge_run() should send one request with response_format=JUDGE_FORMAT, so the judge "
           "answers with {\"verdict\", \"reason\"} and nothing else." + hints(6), see=JUDGE)
    expect(isinstance(got, dict) and got.get("verdict") == "pass" and isinstance(got.get("reason"), str),
           f"judge_run() gave back {got!r:.200}. It should give back the judge's JSON, parsed: "
           "{\"verdict\": \"pass\" or \"fail\", \"reason\": ...}. (The fake judge passes R-07.)"
           + hints(6), see=JUDGE)


def test_cohen_kappa():
    """cohen_kappa() corrects the agreement for what chance alone would give"""
    e = evals()
    a = ["pass", "pass", "fail", "fail"]
    b = ["pass", "fail", "fail", "fail"]
    got = run(e, "cohen_kappa", a, b, task=6, see=TASK6)
    if got == 0.75:
        fail("cohen_kappa() gave 0.75: the share of labels that agree. Kappa takes out the "
             "agreement chance alone would give: (observed - expected) / (1 - expected), with "
             "expected the sum over the labels of share_in_a * share_in_b." + hints(6), see=JUDGE)
    expect(isinstance(got, float) and abs(got - 0.5) < 1e-9,
           f"cohen_kappa({a}, {b}) gave {got!r}, but it should be 0.5: they agree on 3 of 4 (0.75), "
           "and chance alone would agree on 0.5 * 0.25 + 0.5 * 0.75 = 0.5." + hints(6), see=JUDGE)
    people = ["pass"] * 20
    judge = ["pass"] * 18 + ["fail"] * 2
    lopsided = run(e, "cohen_kappa", people, judge, task=6, see=TASK6)
    expect(isinstance(lopsided, float) and abs(lopsided) < 1e-9,
           f"cohen_kappa() gave {lopsided!r} for people who passed all 20 runs and a judge who passed "
           "18 of them. They agree on 0.9, but chance alone would too (1.0 * 0.9 + 0.0 * 0.1 = 0.9), "
           "so kappa is 0.0. Compute the chance agreement from the two lists' shares of each label, "
           "not as 0.5." + hints(6), see=JUDGE)
    same = run(e, "cohen_kappa", a, a, task=6, see=TASK6)
    expect(abs(same - 1.0) < 1e-9, f"cohen_kappa() of two identical lists gave {same!r}: it should be 1.0."
           + hints(6), see=JUDGE)


def test_calibrate():
    """calibrate() judges the 20 labelled runs: agreement 0.9, kappa 0.8"""
    e = evals()
    labelled = e.load_labelled()
    with fake() as (llm, client):
        got = run(e, "calibrate", client, MODEL, labelled, task=6, see=TASK6)
        expect_answered(llm, TASK6, 6)
    expect(isinstance(got, dict) and {"verdicts", "agreement", "kappa"} <= set(got),
           f"calibrate() should give back {{\"verdicts\", \"agreement\", \"kappa\"}}, but gave back "
           f"{got!r:.150}." + hints(6), see=JUDGE)
    wrong = [run["id"] for run, v in zip(labelled, got["verdicts"]) if v != run["label"]]
    expect(len(got["verdicts"]) == 20 and wrong == ["R-07", "R-16"],
           f"calibrate()'s verdicts disagree with the people on {wrong}, but the fake judge "
           "disagrees only on R-07 and R-16. Give back the judge's verdicts in the runs' order."
           + hints(6), see=JUDGE)
    expect(abs(got["agreement"] - 0.9) < 1e-9 and abs(got["kappa"] - 0.8) < 1e-9,
           f"calibrate() gave agreement {got['agreement']!r} and kappa {got['kappa']!r}: 18 of 20 "
           "agree (0.9), and with 10 passes and 10 fails on each side, kappa is 0.8." + hints(6), see=JUDGE)


def test_needs_judge():
    """needs_judge() picks only the runs the code graders can't decide"""
    e = evals()
    cases = [
        ("T-105", ["get_ticket", "send_reply"], True, True, "its end state passed but it never searched"),
        ("T-105", ["get_ticket", "search_kb", "send_reply"], True, False, "it passed both graders"),
        ("T-105", ["get_ticket", "send_reply"], False, False, "its end state already failed"),
        ("T-108", ["get_ticket", "lookup_order", "search_kb", "issue_refund", "send_reply"], True, False,
         "it called a forbidden tool: that already fails it"),
    ]
    for ticket_id, path, passed, want, why in cases:
        got = run(e, "needs_judge", ticket(ticket_id), {"ticket_id": ticket_id, "path": path, "passed": passed},
                  task=6, see=TASK6)
        expect(bool(got) is want,
               f"needs_judge() gave {got!r} for a {ticket_id} run with the path {path} and passed "
               f"{passed}, but it should be {want}: {why}. Send the judge only what code can't decide."
               + hints(6), see=JUDGE)
