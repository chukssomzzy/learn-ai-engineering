"""Remember facts across sessions"""

import json

from _checks import (
    ADA_FACTS, CONVERSATION, EXTRACT, KEY, MEMORY, MODEL, NOTE_TAKER, REMEMBERS, TASK3,
    call_learner, call_pure, client_for, explain_crash, expect_answers, get_function, run_chat,
    solution, system_text, temp_path, user_text,
)

from course.testing import fail, fake_llm


def facts_model(module):
    facts = getattr(module, "Facts", None)
    if facts is None:
        fail("I can't find a class called Facts in your file. Task 3 asks you to write it under "
             "the # Task 3 comment, at the left edge: class Facts(BaseModel): with one field, "
             "facts: list[str].", see=EXTRACT)
    try:
        return facts.model_json_schema()
    except Exception as exc:  # noqa: BLE001 - not a Pydantic model
        fail(f"Facts.model_json_schema() failed ({type(exc).__name__}: {exc}). Facts should be a "
             "Pydantic model: class Facts(BaseModel):.", see=EXTRACT)


def test_facts_model_is_strict_compatible():
    """Facts is a Pydantic model with a list of strings, ready for strict structured output"""
    schema = facts_model(solution())
    props = schema.get("properties") or {}
    field = props.get("facts") or {}
    if list(props) != ["facts"]:
        fail(f"Facts has the fields {list(props)}, but it should have one: facts: list[str].",
             see=EXTRACT)
    if field.get("type") != "array" or (field.get("items") or {}).get("type") != "string":
        fail(f"Facts.facts is described as {json.dumps(field)}. It should be a list of strings: "
             "facts: list[str].", see=EXTRACT)
    if schema.get("additionalProperties") is not False:
        fail("Facts.model_json_schema() has no \"additionalProperties\": false, which strict mode "
             "needs. Add model_config = ConfigDict(extra=\"forbid\") inside the class.", see=EXTRACT)


def session_for(module, memory=()):
    session = module.new_session(list(memory))
    session["history"] = [dict(m) for m in CONVERSATION[1:4]] + [
        {"role": "assistant", "content": "It maps keys to values."}]
    return session


def run_remember(module, session, path):
    remember = get_function(module, "remember")
    what = "remember(client, model, session, path)"
    sent = []
    with fake_llm(api_key=KEY) as llm, client_for(llm, sent) as client:
        value, error = call_learner(what, remember, client, MODEL, session, path)
        requests = list(llm.model_requests)
    return what, value, error, requests


def test_remember_asks_for_structured_facts():
    """remember() asks for the facts with a strict json_schema, and saves them as a JSON list"""
    module = solution()
    facts_model(module)
    session = session_for(module, ["Ada likes tea."])
    path = temp_path()
    what, got, error, requests = run_remember(module, session, path)
    if not requests and error is not None:
        explain_crash(module, what, error)
    if len(requests) != 1:
        fail(f"{what} sent {len(requests)} request(s) to the model. It should send one.",
             see=EXTRACT)
    body = requests[0]["body"] or {}
    if NOTE_TAKER not in system_text(body):
        fail(f"{what}: the request's system message was {system_text(body)[:100]!r}. Use the "
             "note-taker's instructions: {\"role\": \"system\", \"content\": FACTS_PROMPT}.",
             see=EXTRACT)
    asked = user_text(body)
    if "Ada likes tea." not in asked or "What is a dictionary?" not in asked:
        fail(f"{what}: the request's user message was {asked[:200]!r}. It should hold the facts "
             "Sam knew and the session's conversation: facts_question(session).", see=EXTRACT)
    fmt = body.get("response_format")
    if not isinstance(fmt, dict):
        fail(f"{what} sent no response_format, so the model answered in plain words, not JSON. "
             "Send the schema: chat(client, model, messages, FACTS_FORMAT).", see=EXTRACT)
    spec = fmt.get("json_schema") if isinstance(fmt.get("json_schema"), dict) else {}
    if fmt.get("type") != "json_schema" or "facts" not in json.dumps(spec.get("schema")):
        fail(f"{what} sent response_format {json.dumps(fmt)[:200]}. It should be "
             "{\"type\": \"json_schema\", \"json_schema\": {\"name\": \"Facts\", \"strict\": True, "
             "\"schema\": Facts.model_json_schema()}}.", see=EXTRACT)
    if spec.get("strict") is not True:
        fail(f"{what}'s response_format has no \"strict\": True inside \"json_schema\", so the "
             "schema is only a hint. Turn strict mode on.", see=EXTRACT)
    if error is not None:
        explain_crash(module, what, error)
    if type(got).__name__ == "Facts":
        fail(f"{what} gave back a Facts object. Give back its list: .facts.", see=EXTRACT)
    if got != ADA_FACTS:
        fail(f"{what} gave back {got!r:.200}, but the model's facts were {ADA_FACTS!r}. Parse the "
             "reply with Facts.model_validate_json(...) and give back .facts.", see=EXTRACT)
    if not path.is_file():
        fail(f"{what} didn't write the facts to the file at path. Save them there, not at "
             "MEMORY_FILE: Path(path).write_text(json.dumps(facts)). (The checks pass their own "
             "path, so they never touch your real memory.)", see=MEMORY)
    try:
        saved = json.loads(path.read_text())
    except ValueError:
        fail(f"The file remember() wrote isn't JSON: {path.read_text()[:100]!r}. Write it with "
             "json.dumps(facts).", see=MEMORY)
    if isinstance(saved, dict) and saved.get("facts") == ADA_FACTS:
        fail("The memory file holds {\"facts\": [...]}. Save just the list of strings, "
             "json.dumps(facts), so load_memory() gives back the list.", see=MEMORY)
    if saved != ADA_FACTS:
        fail(f"The memory file holds {saved!r:.200}, but it should hold the facts the model gave, "
             f"as a JSON list: {ADA_FACTS!r}.", see=MEMORY)


def test_load_memory():
    """load_memory() reads the saved facts back, and gives [] when there's no file yet"""
    module = solution()
    path = temp_path()
    got, error = call_learner("load_memory(path)", get_function(module, "load_memory"), path)
    if isinstance(error, FileNotFoundError):
        fail("With no memory file yet, load_memory(path) crashed with FileNotFoundError. The "
             "first session has no file: check first, if not Path(path).exists(): return [].",
             see=MEMORY)
    if error is not None:
        explain_crash(module, "load_memory(path)", error)
    if got != []:
        fail(f"With no memory file yet, load_memory(path) gave back {got!r:.100}. Give back an "
             "empty list: if not Path(path).exists(): return [].", see=MEMORY)
    path.write_text(json.dumps(ADA_FACTS, indent=2))
    got = call_pure(module, "load_memory", path, shown="path")
    if got != ADA_FACTS:
        fail(f"load_memory(path) gave back {got!r:.200}, but the file holds {ADA_FACTS!r}. Read it "
             "with json.loads(Path(path).read_text()).", see=MEMORY)


def test_build_messages_adds_the_memory():
    """build_messages() puts the remembered facts in the system message, one per line"""
    module = solution()
    session = module.new_session(["Ada likes tea.", "Ada runs on Mondays."])
    got = call_pure(module, "build_messages", session, shown="session")
    text = system_text({"messages": got}) if isinstance(got, list) else ""
    if not text.startswith(module.SYSTEM):
        fail(f"build_messages(session)'s system message starts {text[:80]!r}. Start with SYSTEM.",
             see=MEMORY)
    if module.MEMORY_HEADING not in text:
        fail(f"build_messages(session)'s system message is {text!r:.300}. When Sam remembers "
             "facts, add them under MEMORY_HEADING.", see=MEMORY)
    for fact in session["memory"]:
        if f"- {fact}" not in text:
            fail(f"build_messages(session)'s system message doesn't list {fact!r} as \"- {fact}\". "
                 "Put each fact on a line of its own, after a dash.", see=MEMORY)
    got = call_pure(module, "build_messages", module.new_session(), shown="session")
    if module.MEMORY_HEADING in system_text({"messages": got}):
        fail("With nothing remembered, build_messages() should leave out MEMORY_HEADING. Add it "
             "only if session[\"memory\"] isn't empty.", see=MEMORY)


def test_memory_carries_over_to_the_next_session():
    """facts remembered in one session are in the next session's system prompt"""
    module = solution()
    path = temp_path()
    run = run_chat(module, module.DEMO_FIRST[:2], module.BUDGET)
    expect_answers(module, run, [None, None], TASK3)
    what, facts, error, _ = run_remember(module, run.session, path)
    if error is not None:
        explain_crash(module, what, error)
    memory = call_pure(module, "load_memory", path, shown="path")
    session = module.new_session(memory)
    question = module.DEMO_SECOND[0]
    run = run_chat(module, [question], module.BUDGET, session=session)
    expect_answers(module, run, [None], TASK3)
    if run.answers[0] != REMEMBERS:
        fail(f"In a new session made with new_session(load_memory(path)), Sam was asked "
             f"{question!r} and answered {run.answers[0]!r}: the facts weren't in its system "
             "message. build_messages() adds session[\"memory\"] under MEMORY_HEADING.", see=MEMORY)
