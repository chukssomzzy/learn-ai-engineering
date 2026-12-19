"""Run it on a real model"""

from _checks import ENV, TASK5

from course.testing import (expect, expect_env_not_tracked, expect_live_run,
                            expect_no_keys_committed, fail)

SAMPLE = 10  # the live run judges the first 10 labelled answers: one call each

# What a failed call's status means, for the message when too few calls succeeded.
STATUS = {
    502: "502 means `course live` couldn't reach your provider: a wrong LLM_BASE_URL in the .env "
         "at the top of the course folder, the provider down, or, with Ollama, Ollama not running "
         "on this machine (`ollama serve`)",
    429: "429 is a free-tier rate limit: wait a minute (or until tomorrow, for a daily limit), "
         "then run it again",
    401: "401 means a wrong key: check LLM_API_KEY",
    403: "403 means the provider refused your key: check LLM_API_KEY",
    402: "402 means the key's project has billing on with no credit: make a key in a new project, "
         "on the free tier",
    400: "400 means the provider refused the request: its message is in reply_preview in the "
         "record (one about response_format: pick another model, see Real models)",
    404: "404 usually means a wrong LLM_BASE_URL or LLM_MODEL",
}


def live_record():
    """The committed live_run.json, with at least SAMPLE calls that got a 200."""
    record = expect_live_run("llm-judges", min_calls=0, see=TASK5)
    calls = record["calls"]
    ok = [c for c in calls if c.get("status") == 200]
    if len(ok) < SAMPLE:
        failed = sorted({c.get("status") for c in calls if c.get("status") != 200}, key=str)
        why = "; ".join(STATUS.get(status, f"{status}: read the error the run printed")
                        for status in failed)
        why = f" The others failed with status {', '.join(map(str, failed))}. {why}." if failed else ""
        fail(f"The committed work/llm-judges/live_run.json has {len(ok)} successful call(s) to the "
             f"model, and this task needs at least {SAMPLE}.{why} A failed run still saves "
             "live_run.json: fix the cause, run `uv run course live llm-judges` again, and commit "
             "the new file.", see=TASK5)
    return record


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/llm-judges"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, with a verdict from a real model for each of 10 answers"""
    live_record()


def test_live_run_judged_the_answers():
    """the live run asked for verdicts: its replies hold "verdict\""""
    record = live_record()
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
