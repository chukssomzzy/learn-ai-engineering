"""A/B test two prompts"""

from _checks import (AB, SIGN, TASK3, bot, bot_requests, close, fake, judge_requests, ref_ab,
                     run, solution, text_of)

from course.testing import expect, fail


def test_sign_test():
    """sign_test() is the coin-toss chance of a split at least this lopsided, either way"""
    s = solution()
    got = run(s, "sign_test", 6, 0, task="Task 3", see=TASK3)
    if close(got, 1 / 64):
        fail("sign_test(6, 0) gave 1/64 = 0.016: the chance of 6 heads in a row. A split as "
             "lopsided the OTHER way (6 tails) would be just as surprising, so count both: double "
             "it, 0.031.", see=SIGN)
    expect(close(got, 2 / 64),
           f"sign_test(6, 0) gave {got!r}, but it should be 2 / 64 = 0.031: 6 of 6 the same way, "
           "or the other way, out of 2 ** 6 equally likely results.", see=SIGN)
    got = run(s, "sign_test", 1, 8, task="Task 3", see=TASK3)
    if close(got, 2 * 9 / 512):
        fail("sign_test(1, 8) gave 0.035: you counted only the splits of exactly 8 to 1. Count "
             "every split at least as lopsided: 8 to 1 AND 9 to 0, with math.comb(9, 8) + "
             "math.comb(9, 9).", see=SIGN)
    expect(close(got, 2 * 10 / 512),
           f"sign_test(1, 8) gave {got!r}, but it should be 2 × (math.comb(9, 8) + math.comb(9, 9)) "
           "/ 2 ** 9 = 0.039. n is wins + losses (9), k the bigger of the two (8): add math.comb(n, i) "
           "for i from k to n, double it, divide by 2 ** n.", see=SIGN)
    got = run(s, "sign_test", 3, 3, task="Task 3", see=TASK3)
    expect(close(got, 1.0),
           f"sign_test(3, 3) gave {got!r}. An even split is as unsurprising as can be: doubling "
           "goes past 1 there, so give back min(1.0, p).", see=SIGN)
    got = run(s, "sign_test", 0, 0, task="Task 3", see=TASK3)
    expect(close(got, 1.0),
           f"sign_test(0, 0) gave {got!r}. With no wins and no losses (only ties) nothing tells "
           "the prompts apart: give back 1.0 (and don't divide by zero).", see=SIGN)


def test_ab_test():
    """ab_test() answers each dev question with both prompts, from its chunks, and judges both"""
    s = solution()
    b = bot()
    with fake() as llm:
        got = run(s, "ab_test", s.DEV, task="Task 3", see=TASK3)
        answers = bot_requests(llm)
        judged = judge_requests(llm)
    n = len(s.DEV)
    systems = [(r["body"]["messages"][0] or {}).get("content") for r in answers]
    expect(systems.count(b.SYSTEM) == n and systems.count(s.PROMPT_B) == n and len(answers) == 2 * n,
           f"ab_test() asked the bot {len(answers)} time(s): {systems.count(b.SYSTEM)} with the bot's "
           f"own prompt and {systems.count(s.PROMPT_B)} with PROMPT_B. It should ask each of the "
           f"{n} questions twice: bot.answer(question, chunks, system=bot.SYSTEM) and "
           "bot.answer(question, chunks, system=PROMPT_B).", see=AB)
    for case in s.DEV:
        mine = [r for r in answers if f"Question: {case['question']}" in text_of(r)]
        if len(mine) != 2 or not all(f'<chunk id="{i}">' in text_of(r) for r in mine for i in case["chunks"]):
            fail(f"ab_test() didn't answer {case['id']} from its own chunks, twice. For each case, "
                 "chunks = chunks_of(case[\"chunks\"]), then bot.answer(case[\"question\"], chunks, "
                 "system=...).", see=AB)
    expect(len(judged) == 2 * n,
           f"ab_test() sent {len(judged)} request(s) to the judge, but it should judge both answers "
           f"to each of the {n} questions: {2 * n}.", see=AB)
    if not (isinstance(got, (tuple, list)) and len(got) == 2 and all(isinstance(g, dict) for g in got)):
        fail(f"ab_test() should give back two dictionaries, good_a and good_b, but gave back "
             f"{got!r:.150}. End with `return good_a, good_b`.", see=AB)
    want_a, want_b = ref_ab(s.DEV)
    good_a, good_b = got
    if (good_a, good_b) == (want_b, want_a):
        fail("ab_test() gave back B's results first. Give back (good_a, good_b): A is the bot's "
             "own prompt, bot.SYSTEM.", see=AB)
    for name, mine, want in (("good_a", good_a, want_a), ("good_b", good_b, want_b)):
        if mine != want:
            wrong = sorted(set(mine.items()) ^ set(want.items()), key=str)
            case_id = wrong[0][0]
            fail(f"ab_test()'s {name} is wrong for {case_id}: it should be {want.get(case_id)!r}, "
                 f"but it's {mine.get(case_id, '(left out)')!r}. Store True when the judge says "
                 "\"good\" (verdict == \"good\"), else False, under the case's id. Judge the bot's "
                 "own answer: reply[\"answer\"].", see=AB)
