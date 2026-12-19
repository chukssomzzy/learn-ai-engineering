"""Check it against 30 human labels"""

from _checks import (CONFUSION, KAPPA, TASK2, TRUST, chunks_of, close, fake, human, read_answers,
                     ref_agreement, ref_judge, ref_kappa, run, solution, text_of)

from course.testing import expect, fail

# A made-up check of a judge: 19 + 7 agree, 3 + 1 don't.
TABLE = {"good": {"good": 19, "bad": 3}, "bad": {"good": 1, "bad": 7}}
# A judge that says "good" to everything, on 20 good and 10 bad answers.
ALWAYS_GOOD = {"good": {"good": 20, "bad": 10}, "bad": {"good": 0, "bad": 0}}
# Checks of other sizes, so a function that divides by 30 instead of the table's total shows.
TABLE_20 = {"good": {"good": 11, "bad": 2}, "bad": {"good": 3, "bad": 4}}
TABLE_10 = {"good": {"good": 5, "bad": 1}, "bad": {"good": 1, "bad": 3}}


def total(table):
    return sum(table["good"].values()) + sum(table["bad"].values())


def test_judge_all():
    """judge_all() judges each of the 30 labelled answers once, from its own chunks"""
    s = solution()
    entries = read_answers()
    with fake() as llm:
        got = run(s, "judge_all", entries, task="Task 2", see=TASK2)
        sent = llm.model_requests
    with fake():
        want = {e["id"]: ref_judge(e["question"], chunks_of(e["chunks"]), e["answer"]) for e in entries}
    expect(isinstance(got, dict) and set(got) == set(want),
           f"judge_all() should give back a dictionary with one item per answer, its id as the "
           f"key, but gave back {got!r:.150}.", see=TASK2)
    expect(len(entries) <= len(sent) <= len(entries) + 1,
           f"judge_all() sent {len(sent)} requests for {len(entries)} answers. Judge each answer "
           "once, with judge(): one request each (and one retry, for a17's fenced reply).",
           see=TASK2)
    for entry in entries:
        texts = [text_of(r) for r in sent if entry["answer"] in text_of(r)]
        if not any(all(chunk_id in text for chunk_id in entry["chunks"]) for text in texts):
            fail(f"judge_all() judged {entry['id']} without the chunks the bot was given. Call "
                 "judge() with the entry's own question, chunks (chunks_of(entry[\"chunks\"])) "
                 "and answer.", see=TASK2)
        mine = got[entry["id"]]
        if not isinstance(mine, dict) or mine.get("verdict") != want[entry["id"]]["verdict"]:
            fail(f"judge_all()[{entry['id']!r}] is {mine!r:.150}, but the fake model's verdict on "
                 f"that answer is {want[entry['id']]['verdict']!r}. Call judge() with the entry's "
                 "own question, chunks (chunks_of(entry[\"chunks\"])) and answer, and store what it "
                 "gives back under the entry's id.", see=TASK2)


def test_confusion():
    """confusion() counts the answers by the judge's verdict, then the human label"""
    s = solution()
    # a6 has a human label but no verdict (the judge's reply couldn't be read): it isn't counted
    judged = {"a1": "good", "a2": "good", "a3": "bad", "a4": "good", "a5": "bad", "a7": "good"}
    labels = {"a1": "good", "a2": "bad", "a3": "bad", "a4": "good", "a5": "good", "a6": "bad",
              "a7": "bad"}
    got = run(s, "confusion", judged, labels, task="Task 2", see=TASK2)
    want = {"good": {"good": 2, "bad": 2}, "bad": {"good": 1, "bad": 1}}
    expect(isinstance(got, dict) and set(got) == {"good", "bad"}
           and all(isinstance(got[v], dict) for v in got),
           f"confusion() should give back {{\"good\": {{\"good\": n, \"bad\": n}}, \"bad\": {{...}}}}, "
           f"but gave back {got!r:.150}.", see=CONFUSION)
    if got == {"good": {"good": 2, "bad": 1}, "bad": {"good": 2, "bad": 1}}:
        fail("confusion() put the human label first. The judge's verdict comes first: "
             "table[verdict][label] += 1, so table[\"good\"][\"bad\"] counts \"the judge said "
             "good, the human said bad\".", see=CONFUSION)
    expect(got == want,
           f"confusion() gave {got}, but it should be {want}: a1 and a4 are good by both, a3 bad "
           "by both, a2 and a7 are judge good and human bad (table[\"good\"][\"bad\"]), a5 judge "
           "bad and human good. Count only the ids in `judged`.", see=CONFUSION)


def test_agreement():
    """agreement() is the share of answers where the judge and the human agree"""
    s = solution()
    got = run(s, "agreement", TABLE, task="Task 2", see=TASK2)
    if close(got, 26):
        fail("agreement() gave 26: that's how many agree. Divide by the number of answers in the "
             "table (all four cells added up), 30.", see=TRUST)
    expect(close(got, 26 / 30),
           f"agreement() gave {got!r} for the table {TABLE}, but it should be 26 / 30 = 0.867: "
           "good-good plus bad-bad, over all four cells.", see=TRUST)
    for table in (TABLE_20, TABLE_10):
        got = run(s, "agreement", table, task="Task 2", see=TASK2)
        agree = table["good"]["good"] + table["bad"]["bad"]
        if close(got, agree / 30):
            fail(f"agreement() gave {got:.3f} for a table of {total(table)} answers ({table}): "
                 f"that's {agree} / 30. Divide by this table's own total, all four cells added up, "
                 "not by 30: a live run judges 10 answers.", see=TRUST)
        expect(close(got, ref_agreement(table)),
               f"agreement() gave {got!r} for the table {table}, but it should be {agree} / "
               f"{total(table)} = {ref_agreement(table):.3f}: good-good plus bad-bad, over all four "
               "cells.", see=TRUST)


def test_kappa():
    """kappa() computes Cohen's kappa from the table"""
    s = solution()
    got = run(s, "kappa", ALWAYS_GOOD, task="Task 2", see=TASK2)
    if close(got, 2 / 3):
        fail("kappa() gave 0.67 for a judge that says \"good\" to everything: that's its "
             "agreement. Kappa takes away the agreement expected by chance: "
             "(observed - expected) / (1 - expected). Here expected is 0.67 too, so kappa is 0.",
             see=KAPPA)
    expect(close(got, 0.0),
           f"kappa() gave {got!r} for a judge that says \"good\" to all 30 answers (20 good, 10 bad "
           "by the human labels). It should be 0: such a judge agrees exactly as often as chance.",
           see=KAPPA)
    got = run(s, "kappa", TABLE, task="Task 2", see=TASK2)
    want = ref_kappa(TABLE)
    observed = ref_agreement(TABLE)
    expected = (22 / 30) * (20 / 30) + (8 / 30) * (10 / 30)
    if close(got, observed - expected):
        fail(f"kappa() gave {got:.3f}: that's observed - expected. Divide it by (1 - expected), "
             "the most agreement there was to win above chance.", see=KAPPA)
    if close(got, (observed - (22 / 30) * (20 / 30)) / (1 - (22 / 30) * (20 / 30))):
        fail("kappa()'s chance agreement left out the chance that both say \"bad\". Expected is "
             "P(judge good) × P(human good) + P(judge bad) × P(human bad).", see=KAPPA)
    expect(close(got, want),
           f"kappa() gave {got!r} for the table {TABLE}, but it should be {want:.3f}. Observed is "
           f"26 / 30; expected is 22/30 × 20/30 + 8/30 × 10/30 = {expected:.3f}; kappa is "
           "(observed - expected) / (1 - expected). P(judge good) is the \"good\" row's total over "
           "all; P(human good) is the \"good\" column's.", see=KAPPA)
    for table in (TABLE_20, TABLE_10):
        got = run(s, "kappa", table, task="Task 2", see=TASK2)
        want = ref_kappa(table)
        expect(close(got, want),
               f"kappa() gave {got!r} for a table of {total(table)} answers ({table}), but it "
               f"should be {want:.3f}. Work every share out of this table's own total, all four "
               "cells added up, never a fixed 30: a live run judges 10 answers.", see=KAPPA)


def test_disagreements():
    """disagreements() lists the ids where the judge and the human differ, sorted"""
    s = solution()
    judged = {"a12": "bad", "a07": "good", "a01": "good", "a24": "good"}
    labels = {"a12": "good", "a07": "bad", "a01": "good", "a24": "bad", "a30": "good"}
    got = run(s, "disagreements", judged, labels, task="Task 2", see=TASK2)
    expect(isinstance(got, list) and sorted(got) == ["a07", "a12", "a24"],
           f"disagreements() gave {got!r}, but the judge and the human differ on a07, a12 and a24.",
           see=TRUST)
    expect(got == ["a07", "a12", "a24"],
           f"disagreements() gave {got}: the right ids, but not sorted. Use sorted(...).",
           see=TRUST)


def test_the_judge_on_the_human_labels():
    """on the 30 labelled answers, the judge agrees 26 times: kappa 0.68"""
    s = solution()
    entries = read_answers()
    with fake():
        results = run(s, "judge_all", entries, task="Task 2", see=TASK2)
    judged = {i: r["verdict"] for i, r in results.items() if r["verdict"] is not None}
    table = run(s, "confusion", judged, human(entries), task="Task 2", see=TASK2)
    expect(table == {"good": {"good": 19, "bad": 3}, "bad": {"good": 1, "bad": 7}},
           f"Your confusion table for the 30 answers is {table}, but the fake judge's verdicts "
           "give {'good': {'good': 19, 'bad': 3}, 'bad': {'good': 1, 'bad': 7}}.", see=CONFUSION)
    got = run(s, "kappa", table, task="Task 2", see=TASK2)
    expect(close(got, ref_kappa(table)),
           f"kappa() of your table is {got!r}, but it should be {ref_kappa(table):.2f}.", see=KAPPA)
    differ = run(s, "disagreements", judged, human(entries), task="Task 2", see=TASK2)
    expect(differ == ["a07", "a12", "a19", "a24"],
           f"disagreements() on the 30 answers gave {differ}, but they're a07, a12, a19 and a24.",
           see=TRUST)
