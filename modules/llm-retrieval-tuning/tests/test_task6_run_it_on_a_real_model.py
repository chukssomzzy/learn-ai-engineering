"""Run it on a real model"""

from _checks import ENV, REWRITING, TASK6, dev_cases, fake, run, solution

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail

DEV_SIZE = 13  # one rewrite per dev question with a lesson

STASH = "Where can I put my unfinished changes before switching branches?"
TMP = "How do I give a test a temporary folder?"
CANCEL = "How do I cancel a merge that went wrong?"


def test_rewrite_query_asks_the_model():
    """rewrite_query() sends REWRITE and the question, and gives back the query"""
    s = solution()
    with fake() as llm:
        got = run(s, "rewrite_query", "How do I make my own exception type?", task="Task 6", see=TASK6)
        sent = llm.model_requests
    if not sent:
        fail("rewrite_query() never called the model. Send the messages with the given chat(): "
             "chat(messages).", see=REWRITING)
    expect(len(sent) == 1,
           f"rewrite_query() called the model {len(sent)} times for one question: once is enough.",
           see=REWRITING)
    messages = sent[0]["body"]["messages"]
    roles = [m.get("role") for m in messages]
    expect(roles == ["system", "user"],
           f"rewrite_query() sent messages with the roles {roles}: send two, the system prompt "
           "REWRITE, then the question as the user's message.", see=REWRITING)
    expect(messages[0].get("content") == s.REWRITE,
           "rewrite_query()'s system message isn't REWRITE: send the starter's REWRITE as it is.",
           see=REWRITING)
    expect("How do I make my own exception type?" in str(messages[1].get("content")),
           f"rewrite_query()'s user message is {messages[1].get('content')!r:.100}: send the question.",
           see=REWRITING)
    expect("seed" not in sent[0]["body"],
           "rewrite_query() sent a `seed`. Leave it out: chat() sends what the request needs.",
           see=REWRITING)
    expect(got == "custom exception class inherits from Exception, raise",
           f"rewrite_query() gave back {got!r}, but the model replied "
           "'custom exception class inherits from Exception, raise'. Give back its reply.",
           see=REWRITING)


def test_rewrite_query_cleans_the_reply():
    """rewrite_query() keeps the first line, without quotes, and falls back to the question"""
    s = solution()
    with fake():
        got = run(s, "rewrite_query", STASH, task="Task 6", see=TASK6)
        expect(got == "git stash save uncommitted changes before switching branch",
               f"For a reply in quotes, rewrite_query() gave back {got!r}. Take the quotes off: "
               ".strip('\"'), after .strip() for the spaces.", see=REWRITING)
        got = run(s, "rewrite_query", TMP, task="Task 6", see=TASK6)
        expect(got == "pytest tmp_path fixture temporary directory",
               f"For a reply with a second paragraph, rewrite_query() gave back {got!r:.120}. Keep "
               "only the first line that isn't blank: a real model sometimes explains itself "
               "after the query.", see=REWRITING)
    empty = {"model": "course-model", "rules": [], "default": {"text": "  \n"}}
    with fake(empty):
        got = run(s, "rewrite_query", CANCEL, task="Task 6", see=TASK6)
    expect(got == CANCEL,
           f"When the model's reply is blank, rewrite_query() gave back {got!r}. Search with the "
           "question as it was asked instead: an empty query finds nothing.", see=REWRITING)


def test_rewrite_query_waits_when_rate_limited():
    """rewrite_query() goes through chat(), which waits and tries again on 429"""
    s = solution()
    with fake() as llm:
        got = run(s, "rewrite_query", CANCEL, task="Task 6", see=TASK6)
        statuses = [r["status"] for r in llm.model_requests]
    expect(statuses == [429, 200] and got == "git merge --abort cancel a merge with conflicts",
           f"The fake model answers this question with 429 (too many requests) first. "
           f"rewrite_query() got {statuses} and gave back {got!r:.80}. Send your messages with "
           "chat(), which waits and tries again, as a free tier needs.", see=REWRITING)


def test_rewritten_cases():
    """rewritten_cases() rewrites each question once, and leaves the cases it's given alone"""
    s = solution()
    cases = dev_cases()[:3]
    before = [dict(case) for case in cases]
    with fake() as llm:
        got = run(s, "rewritten_cases", cases, task="Task 6", see=TASK6)
        calls = len(llm.model_requests)
    expect(cases == before,
           "rewritten_cases() changed the cases it was given. Make a copy of each, "
           "new = dict(case), and change the copy's question: the original questions are still "
           "needed, to compare.", see=REWRITING)
    expect(isinstance(got, list) and len(got) == 3,
           f"rewritten_cases() of 3 cases gave back {got!r:.100}: a list of 3 cases.", see=REWRITING)
    expect(calls == 4,  # the first dev question is rate-limited once
           f"rewritten_cases() of 3 cases called the model {calls} times (counting one retry): "
           "rewrite each question once, with rewrite_query().", see=REWRITING)
    expect([c.get("id") for c in got] == [c["id"] for c in cases]
           and all(c.get("lesson") == o["lesson"] and c.get("phrase") == o["phrase"]
                   for c, o in zip(got, cases)),
           "rewritten_cases() should keep each case's id, lesson and phrase, and change only its "
           "question.", see=REWRITING)
    expect([c.get("question") for c in got][1:] == [
        "custom exception class inherits from Exception, raise",
        "git stash save uncommitted changes before switching branch"],
           f"rewritten_cases() gave the questions {[c.get('question') for c in got]}: each should "
           "be rewrite_query() of the case's question.", see=REWRITING)


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/llm-retrieval-tuning"], see=ENV)


def test_live_run_rewrote_the_dev_questions():
    """live_run.json is committed, with a real model's rewrite of each dev question"""
    record = expect_live_run("llm-retrieval-tuning", min_calls=DEV_SIZE, see=TASK6)
    ok = [c for c in record["calls"] if c.get("status") == 200]
    chats = [c for c in ok if str(c.get("path", "")).endswith("/chat/completions")]
    expect(len(chats) >= DEV_SIZE,
           f"Your live run has {len(chats)} successful chat call(s), and rewriting the {DEV_SIZE} "
           "dev questions makes one each. Run `uv run course live llm-retrieval-tuning` again "
           "(finish Tasks 1 to 6 first), and commit the new live_run.json.", see=TASK6)
    rewrites = [c for c in chats if c.get("message_count") == 2]
    expect(len(rewrites) >= DEV_SIZE,
           f"Only {len(rewrites)} of the live run's calls look like rewrite_query()'s (a system "
           "prompt and one question, so message_count 2). The live run should run "
           "`tune.py --rewrite`: run `uv run course live llm-retrieval-tuning` again.", see=TASK6)
