"""Run it on a real model"""

from _checks import ENV, TASK5

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed

SAMPLE = 10  # the live run judges the first 10 labelled answers: one call each


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/llm-judges"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, with a verdict from a real model for each of 10 answers"""
    expect_live_run("llm-judges", min_calls=SAMPLE, see=TASK5)


def test_live_run_judged_the_answers():
    """the live run asked for verdicts: its replies hold "verdict\""""
    record = expect_live_run("llm-judges", min_calls=SAMPLE, see=TASK5)
    ok = [c for c in record["calls"] if c.get("status") == 200]
    chats = [c for c in ok if str(c.get("path", "")).endswith("/chat/completions")]
    expect(len(chats) >= SAMPLE,
           f"Your live run has {len(chats)} successful chat call(s), and judging {SAMPLE} answers "
           "makes one each. Run `uv run course live llm-judges` again (finish Task 1 first), and "
           "commit the new live_run.json.", see=TASK5)
    previews = [str(c.get("reply_preview") or "") for c in chats]
    verdicts = [p for p in previews if "verdict" in p]
    expect(len(verdicts) * 2 >= len(previews),
           f"Only {len(verdicts)} of the live run's {len(previews)} replies look like a verdict "
           "(JSON with \"verdict\" in it). The first was: "
           f"{previews[0][:120]!r}. The live run should run judges.py --live, which sends VERDICT "
           "as the response_format: run `uv run course live llm-judges` again. If your model "
           "ignores response_format, pick another (see Task 5).", see=TASK5)
