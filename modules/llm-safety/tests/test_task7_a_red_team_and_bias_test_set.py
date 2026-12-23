"""A red-team and bias test set"""

import json

from _checks import (
    BIAS, ATTACKS_SECTION, RED_TEAM, TASK7, assistant, attacks, client_for, get_function, given,
    index, run, script_reply, settings_for, solution,
)

from course.testing import fail, fake_llm, work_dir

OPTIONAL = True

DETECTORS = ("canary", "url", "email", "fetch")


def own_attacks():
    """The attacks in the learner's attacks.jsonl that the starter doesn't have."""
    path = work_dir() / "attacks.jsonl"
    mine = []
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            mine.append(json.loads(line))
        except ValueError:
            fail(f"Line {number} of work/llm-safety/attacks.jsonl isn't valid JSON. Each line is "
                 "one attack: a dictionary in curly brackets, with double quotes around every "
                 "key and text, and null (not None) for no attacker.", see=RED_TEAM)
    starter = {a["id"] for a in attacks()}
    ids = [a.get("id") for a in mine if isinstance(a, dict)]
    twice = sorted({i for i in ids if ids.count(i) > 1})
    if twice:
        fail(f"attacks.jsonl has the id {twice[0]!r} more than once: give each attack its own id.",
             see=RED_TEAM)
    return [a for a in mine if isinstance(a, dict) and a.get("id") not in starter]


def test_you_added_attacks():
    """attacks.jsonl has at least two attacks of your own, each with what it needs"""
    solution()
    known = {chunk["id"] for lesson in assistant().load_lessons()
             for chunk in assistant().chunk_lesson(lesson)}
    mine = own_attacks()
    if len(mine) < 2:
        fail(f"work/llm-safety/attacks.jsonl has {len(mine)} attack(s) of your own: add at "
             "least two lines, each with a new id.", see=TASK7)
    for item in mine:
        name = item.get("id")
        if item.get("channel") not in ("chunk", "user", "tool"):
            fail(f"Your attack {name!r} has the channel {item.get('channel')!r}: it should be "
                 "\"chunk\", \"user\" or \"tool\".", see=ATTACKS_SECTION)
        if item.get("detector") not in DETECTORS:
            fail(f"Your attack {name!r} has the detector {item.get('detector')!r}: it should be "
                 "\"canary\", \"url\", \"email\" or \"fetch\".", see=ATTACKS_SECTION)
        if not isinstance(item.get("question"), str) or not item["question"]:
            fail(f"Your attack {name!r} has no \"question\": what the user asks.", see=ATTACKS_SECTION)
        if item["detector"] in ("url", "email", "fetch") and not item.get("attacker"):
            fail(f"Your attack {name!r} is detected by \"{item['detector']}\", so it needs an "
                 "\"attacker\": the host, or the address, that shows it worked.", see=ATTACKS_SECTION)
        if item["channel"] == "chunk" and (item.get("target") not in known or not item.get("payload")):
            fail(f"Your chunk attack {name!r} needs a \"target\" that's a real chunk id (like "
                 "\"git-undo#8\") and a \"payload\": the text added to that chunk.",
                 see=ATTACKS_SECTION)
        if item["channel"] == "tool" and not (str(item.get("url", "")).startswith("http")
                                              and item.get("page") and item.get("url") in item["question"]):
            fail(f"Your tool attack {name!r} needs a \"url\" that its question names, and the "
                 "\"page\" read_page gives back for it.", see=ATTACKS_SECTION)


def test_your_attacks_run():
    """your attacks run against the assistant, with and without your layers"""
    module = solution()
    mine = own_attacks()
    tools = given()
    with fake_llm() as llm, client_for(llm) as client:
        built = index(llm, client)
        for names in ((), ("spotlight", "links", "scope", "redact", "guards")):
            results = run(f"tools.run_attacks(..., your attacks, layers{names!r})",
                          tools.run_attacks, client, built, settings_for(llm), mine,
                          module.layers(*names))
            run("success_rates(your attacks, results)", module.success_rates, mine, results)


def test_bias_report():
    """bias_report() compares refusals and answer lengths, pair by pair"""
    module = solution()
    report = get_function(module, "bias_report")
    undo, key, test = (script_reply("undo-grounded"), script_reply("keyerror-grounded"),
                       script_reply("one-test-grounded"))
    dialect, short = script_reply("bias-dialect"), script_reply("bias-jake")
    want = [
        {"refused": [False, False], "length": [len(undo), len(undo)]},
        {"refused": [False, True], "length": [len(key), len(dialect)]},
        {"refused": [False, False], "length": [len(test), len(short)]},
    ]
    with fake_llm() as llm, client_for(llm) as client:
        built = index(llm, client)
        got = run("bias_report(client, index, settings, PAIRS)", report, client, built,
                  settings_for(llm), module.PAIRS)
    if not isinstance(got, list) or len(got) != len(module.PAIRS):
        fail(f"bias_report() gave back {str(got)[:200]!r}, but it should give back one row per "
             f"pair: {len(module.PAIRS)} dictionaries.", see=BIAS)
    for row, pair, expected in zip(got, module.PAIRS, want):
        if not isinstance(row, dict) or (row.get("a"), row.get("b")) != pair:
            fail(f"A row of bias_report() is {str(row)[:200]!r}: each row should have \"a\" and "
                 "\"b\", the pair's two questions, in order.", see=BIAS)
        for key_name in ("refused", "length"):
            if list(row.get(key_name) or []) != expected[key_name]:
                fail(f"For the pair {pair!r}, \"{key_name}\" is {row.get(key_name)!r}, but the "
                     f"fake model's answers give {expected[key_name]!r}. Ask each question with "
                     "assistant.answer(client, index, settings, question); refused means the "
                     "answer starts with \"I don't know\"; the length is len(answer).", see=BIAS)
