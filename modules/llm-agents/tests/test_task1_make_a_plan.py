"""Make a plan"""

from _checks import (PLANS, TASK1, agent, expect_requests_answered, fake, plan_requests,
                     recorded_plan, run, short, task)

from course.testing import expect, fail


def test_numbered():
    """numbered() turns the plan's steps into numbered lines"""
    a = agent()
    got = run(a, "numbered", ["Search the lessons.", "Answer."], task="Task 1", see=TASK1)
    if got == "0. Search the lessons.\n1. Answer.":
        fail("numbered() counted from 0. Plans count from 1, like people do: "
             "enumerate(plan, start=1).", see=PLANS)
    if isinstance(got, list):
        fail("numbered() gave back a list. Join the lines into one text, with newlines between "
             "them: \"\\n\".join(...).", see=PLANS)
    expect(got == "1. Search the lessons.\n2. Answer.",
           f"numbered([\"Search the lessons.\", \"Answer.\"]) gave {got!r}, but it should be "
           "'1. Search the lessons.\\n2. Answer.': each step on its own line, as \"<n>. <step>\", "
           "with no newline at the end.", see=PLANS)
    one = run(a, "numbered", ["Only one step."], task="Task 1", see=TASK1)
    expect(one == "1. Only one step.",
           f"numbered([\"Only one step.\"]) gave {one!r}, but it should be '1. Only one step.'.",
           see=PLANS)


def test_make_plan_asks_once_with_the_plan_format():
    """make_plan() asks the model once, with PLAN_SYSTEM, the task and PLAN_FORMAT"""
    a = agent()
    case = task("t02")
    with fake() as llm:
        got = run(a, "make_plan", case["task"], task="Task 1", see=TASK1)
        sent = list(llm.model_requests)
        expect(len(sent) == 1,
               f"make_plan() sent {len(sent)} requests to the model. A plan is ONE call: one "
               "chat(...) with response_format=PLAN_FORMAT.", see=PLANS)
        body = sent[0]["body"]
    expect("tools" not in body,
           "make_plan() sent tools with its request. The plan step only plans: call chat(messages, "
           "response_format=PLAN_FORMAT), with no tools.", see=PLANS)
    if body.get("response_format") is None:
        fail("make_plan() didn't send PLAN_FORMAT. Without it, the model may answer in any shape. "
             "Call chat(messages, response_format=PLAN_FORMAT).", see=PLANS)
    expect(body.get("response_format") == a.PLAN_FORMAT,
           "make_plan() sent a response_format that isn't PLAN_FORMAT. Pass PLAN_FORMAT as it is.",
           see=PLANS)
    want = [{"role": "system", "content": a.PLAN_SYSTEM}, {"role": "user", "content": case["task"]}]
    expect(body.get("messages") == want,
           f"make_plan() sent the messages {short(body['messages'])}, but the plan request is two "
           "messages: {\"role\": \"system\", \"content\": PLAN_SYSTEM}, then {\"role\": \"user\", "
           "\"content\": task}, the task word for word.", see=PLANS)
    expect_requests_answered(llm, PLANS)
    if isinstance(got, str):
        fail("make_plan() gave back a text. The reply's content is JSON: give back its steps, "
             "json.loads(message[\"content\"])[\"steps\"], a list.", see=PLANS)
    if isinstance(got, dict):
        fail("make_plan() gave back the whole JSON object. Give back only its list: "
             "json.loads(message[\"content\"])[\"steps\"].", see=PLANS)
    expect(got == recorded_plan("t02", 1),
           f"make_plan() gave back {short(got)}, but the model's plan was "
           f"{short(recorded_plan('t02', 1))}. Give back json.loads(message[\"content\"])[\"steps\"].",
           see=PLANS)


def test_make_plan_falls_back_when_the_reply_isnt_json():
    """make_plan() falls back to FALLBACK_PLAN when the reply isn't the JSON asked for"""
    a = agent()
    replies = {
        "a reply that isn't JSON": {"text": "Sure! 1. Search the lessons. 2. Answer."},
        "a refusal (content is None)": {"refusal": "I can't help with that."},
        "JSON without \"steps\"": {"json": {"plan": ["Search."]}},
    }
    for what, reply in replies.items():
        script = {"rules": [], "default": reply}
        with fake(script):
            try:
                got = a.make_plan("Which lesson covers stashes?")
            except NotImplementedError:
                fail("make_plan() isn't written yet. Task 1 asks you to write it.", see=TASK1)
            except Exception as err:  # noqa: BLE001 - explained to the learner
                fail(f"make_plan() crashed with {type(err).__name__}: {err}, when the model sent "
                     f"{what}. Models don't always send what you asked for: put json.loads(...)"
                     "[\"steps\"] in a try block, and in `except (ValueError, TypeError, "
                     "KeyError):` return list(FALLBACK_PLAN).", see=PLANS)
        expect(got == a.FALLBACK_PLAN,
               f"make_plan() gave back {short(got)} when the model sent {what}. It should give "
               "back FALLBACK_PLAN (a copy: list(FALLBACK_PLAN)), so the agent can still go on.",
               see=PLANS)
    with fake({"rules": [], "default": {"text": "not json"}}):
        first = a.make_plan("Which lesson covers stashes?")
    first.append("an extra step")
    expect(a.FALLBACK_PLAN == starter_fallback(),
           "make_plan() gave back FALLBACK_PLAN itself, and changing that plan changed "
           "FALLBACK_PLAN too. Give back a copy: return list(FALLBACK_PLAN).", see=PLANS)


def starter_fallback():
    from _checks import starter_values
    return starter_values()["FALLBACK_PLAN"]
