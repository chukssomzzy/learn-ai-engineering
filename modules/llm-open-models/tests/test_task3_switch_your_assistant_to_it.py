"""Switch your assistant to it"""

import os

from _checks import (
    ENV, FIRST_CALL, KEY, OLLAMA, Q4, TASK3, Run, call_learner, client_for, explain_crash,
    get_function, model, run_local, run_with,
    script, solution,
)

from course.testing import expect_env_not_tracked, fail, fake_llm

WAKE = "Are you awake yet?"  # a check's own question: the fake answers it slowly, then quickly
ASLEEP = "Are you still loading?"  # the fake never answers this one in time


class Settings:
    """Set some environment variables for the length of a `with` block."""

    def __init__(self, **values):
        self.values, self.saved = values, {}

    def __enter__(self):
        for name, value in self.values.items():
            self.saved[name] = os.environ.get(name)
            os.environ[name] = value

    def __exit__(self, *exc):
        for name, value in self.saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def test_env_stays_out_of_git():
    """no .env file is tracked by Git"""
    expect_env_not_tracked(see=ENV)


def test_connect_reads_the_settings():
    """connect() reads LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, and waits long enough"""
    s = solution()
    connect = get_function(s, "connect")
    with Settings(LLM_BASE_URL="http://127.0.0.1:9/v1", LLM_API_KEY="ollama",
                  LLM_MODEL="smollm2:360m-instruct-q8_0"):
        run = run_local("connect()", connect)
    got = run.value
    if not (isinstance(got, tuple) and len(got) == 2):
        fail(f"connect() gave back {got!r}, but it should give back two things: "
             "`return client, model`.", see=TASK3)
    client, name = got
    if not hasattr(client, "post") or not hasattr(client, "base_url"):
        fail(f"connect() gave back {type(client).__name__} as the client: make it with "
             "httpx.Client(base_url=..., timeout=..., headers=...).", see=TASK3)
    if str(client.base_url).rstrip("/") != "http://127.0.0.1:9/v1":
        fail(f"connect()'s client goes to {client.base_url}, but LLM_BASE_URL was "
             "http://127.0.0.1:9/v1. Make the client with base_url=os.environ[\"LLM_BASE_URL\"].",
             see=TASK3)
    if client.headers.get("authorization") != "Bearer ollama":
        fail("connect()'s client doesn't send the key from LLM_API_KEY. Give it "
             "headers={\"Authorization\": f\"Bearer {key}\"}: Ollama ignores the key, but the "
             "client must send one.", see=OLLAMA)
    if name != "smollm2:360m-instruct-q8_0":
        fail(f"connect() gave back the model {name!r}, but LLM_MODEL was "
             "'smollm2:360m-instruct-q8_0'. Give it back as it is, tag and all.", see=TASK3)
    timeout = client.timeout.read
    if timeout is None or timeout < 60:
        fail(f"connect()'s client waits {timeout} seconds for an answer. A local model's first "
             "answer waits for it to load into memory: give the client timeout=timeout "
             "(TIMEOUT is 120 seconds).", see=FIRST_CALL)
    with Settings(LLM_BASE_URL="http://127.0.0.1:9/v1", LLM_API_KEY="ollama", LLM_MODEL="m"):
        client, _ = run_local("connect(timeout=7)", connect, timeout=7).value
    if client.timeout.read != 7:
        fail(f"connect(timeout=7) made a client that waits {client.timeout.read} seconds. Use "
             "the timeout argument: httpx.Client(..., timeout=timeout).", see=FIRST_CALL)
    with Settings(LLM_HOSTED_BASE_URL="http://127.0.0.1:9/hosted", LLM_HOSTED_API_KEY="other",
                  LLM_HOSTED_MODEL="hosted-model"):
        run = call_learner(Run(what="connect(prefix=\"LLM_HOSTED_\")"), connect,
                           prefix="LLM_HOSTED_")
    if run.error is not None and "LLM_BASE_URL" in str(run.error):
        fail("connect(prefix=\"LLM_HOSTED_\") looked for LLM_BASE_URL, but with that prefix it "
             "should read LLM_HOSTED_BASE_URL, LLM_HOSTED_API_KEY and LLM_HOSTED_MODEL: build each "
             "name from the prefix, like prefix + \"BASE_URL\".", see=TASK3)
    if run.error is not None:
        explain_crash(run)
    client, name = run.value
    if str(client.base_url).rstrip("/") != "http://127.0.0.1:9/hosted" or name != "hosted-model":
        fail("connect(prefix=\"LLM_HOSTED_\") should read LLM_HOSTED_BASE_URL, LLM_HOSTED_API_KEY "
             "and LLM_HOSTED_MODEL: build each name from the prefix, like prefix + \"BASE_URL\".",
             see=TASK3)


def test_chat_sends_and_gives_back_the_reply():
    """chat() sends the model, the messages and the options, and gives back the whole reply"""
    s = solution()
    chat = get_function(s, "chat")
    messages = [{"role": "user", "content": s.HELLO}]
    with model() as (llm, client):
        run = run_with(llm, f"chat(client, \"{Q4}\", messages, temperature=0)", chat, client, Q4,
                       messages, temperature=0)
    if not run.requests:
        fail("chat() didn't send a request. Send it with post(client, body), from shared.py.",
             see=TASK3)
    body = run.bodies[-1]
    if body.get("model") != Q4:
        fail(f"chat() asked for {body.get('model')!r}, but it was given {Q4!r}. Send the model as "
             "it is: Ollama needs the full tag.", see=OLLAMA)
    if body.get("messages") != messages:
        fail("chat() should send the messages it was given, unchanged.", see=TASK3)
    if body.get("temperature") != 0:
        fail("chat(..., temperature=0) didn't send \"temperature\": 0. Put the options in the "
             "body too: body = {\"model\": model, \"messages\": messages, **options}.", see=TASK3)
    got = run.value
    if not isinstance(got, dict) or "choices" not in got:
        fail(f"chat() gave back {str(got)[:200]!r}, but it should give back the whole reply, the "
             "dictionary post() gives back, so Task 4 can read its \"usage\" too.", see=TASK3)


def test_chat_tries_once_more_after_a_timeout():
    """chat() tries once more when the first answer doesn't come in time, and only once"""
    s = solution()
    chat = get_function(s, "chat")
    with fake_llm(api_key=KEY) as llm, client_for(llm, timeout=1) as client:
        run = run_with(llm, "chat(<a client that waits 1 second>, ...)", chat, client, Q4,
                       [{"role": "user", "content": WAKE}], explain=False)
        tries = len(run.requests)
        if run.error is not None and tries == 1:
            fail(f"chat() crashed with {type(run.error).__name__} when the first answer took longer "
                 "than the client's timeout. That's what a local model's first call does while "
                 "it loads: catch httpx.TimeoutException, and send the same request once more.",
                 see=FIRST_CALL)
        if run.error is not None:
            fail(f"chat() crashed with {type(run.error).__name__}: {str(run.error)[:200]}",
                 see=FIRST_CALL)
        if tries != 2:
            fail(f"chat() sent {tries} requests where the first timed out: it should send the same "
                 "request exactly once more.", see=FIRST_CALL)
        if run.requests[0]["body"] != run.requests[1]["body"]:
            fail("chat()'s second try sent a different request from the first: send the same body "
                 "again.", see=FIRST_CALL)
        if not isinstance(run.value, dict) or "choices" not in run.value:
            fail("After its second try, chat() should give back that reply, the whole dictionary.",
                 see=TASK3)
    with fake_llm(api_key=KEY) as llm, client_for(llm, timeout=1) as client:
        run = run_with(llm, "chat(<a model that never answers in time>, ...)", chat, client, Q4,
                       [{"role": "user", "content": ASLEEP}], explain=False)
        tries = len(run.requests)
    if tries > 2:
        fail(f"chat() sent {tries} requests to a model that never answered in time. Try once more "
             "only: a model that doesn't answer twice has a real problem, and a loop would wait "
             "for ever.", see=FIRST_CALL)
    if run.error is None:
        fail("chat() gave back an answer from a model that never answered in time. After the "
             "second timeout, let the error reach the caller: don't catch it again.",
             see=FIRST_CALL)


def test_ask_is_your_assistant():
    """ask() sends the assistant's system prompt and the question, and gives back the text"""
    s = solution()
    ask = get_function(s, "ask")
    question = "What is a Git branch?"
    want = next(r for r in script()["rules"] if r["name"] == "ask-q4")["reply"]["text"]
    with model() as (llm, client):
        run = run_with(llm, f"ask(client, \"{Q4}\", \"{question}\")", ask, client, Q4, question)
    if not run.requests:
        fail("ask() didn't call the model. Use chat(client, model, messages).", see=TASK3)
    messages = run.bodies[-1].get("messages") or []
    if not messages or messages[0] != {"role": "system", "content": s.ASSISTANT_SYSTEM}:
        fail("ask() should send ASSISTANT_SYSTEM as a system message first: "
             "{\"role\": \"system\", \"content\": ASSISTANT_SYSTEM}.", see=TASK3)
    if messages[-1] != {"role": "user", "content": question}:
        fail("ask() should send the question last, as a user message.", see=TASK3)
    if len(run.requests) != 1:
        fail(f"ask() sent {len(run.requests)} requests for one question: send one, through "
             "chat().", see=TASK3)
    if run.value != want:
        fail(f"ask() gave back {str(run.value)[:200]!r}, but the model answered {want[:80]!r}... "
             "Give back the reply's text: reply[\"choices\"][0][\"message\"][\"content\"].",
             see=TASK3)
