"""Structured answers"""

from _checks import (
    CUT_OFF_Q, KEYERROR, PIZZA, REFUSED_Q, STRUCTURED, TASK2, UNDO, UNDO_CHUNKS, ask,
    assistant, chats, evalset, expect_never_both, function, ids, pipeline, run, session, structured,
)

from course.testing import fail


def answer_model(module):
    model = getattr(module, "Answer", None)
    if model is None:
        fail("Answer is still None. Replace it with a Pydantic model: class Answer(BaseModel): "
             "with the fields answer, citations, lesson and confidence.", see=TASK2)
    try:
        from pydantic import BaseModel
    except ImportError:
        fail("pydantic isn't installed: run `uv sync` in the course folder.", see=TASK2)
    if not (isinstance(model, type) and issubclass(model, BaseModel)):
        fail(f"Answer is {model!r}, but it should be a class: class Answer(BaseModel):, with "
             "its fields under it.", see=TASK2)
    return model


def test_answer_model_and_format():
    """Answer has the four fields, forbids others, and ANSWER_FORMAT asks for it in strict mode"""
    module = pipeline()
    model = answer_model(module)
    schema = model.model_json_schema()
    props = schema.get("properties", {})
    if set(props) != {"answer", "citations", "lesson", "confidence"}:
        fail(f"Answer's fields are {sorted(props)}, but they should be exactly answer, "
             "citations, lesson and confidence.", see=STRUCTURED)
    if props["citations"].get("type") != "array" or props["citations"].get("items", {}).get("type") != "string":
        fail("Answer's citations should be a list of text: citations: list[str].", see=STRUCTURED)
    if sorted(props["confidence"].get("enum", [])) != ["high", "low", "medium"]:
        fail("Answer's confidence should allow only \"high\", \"medium\" and \"low\": "
             "confidence: Literal[\"high\", \"medium\", \"low\"].", see=STRUCTURED)
    if schema.get("additionalProperties") is not False:
        fail("Answer's schema allows extra fields, and strict mode needs \"additionalProperties\": "
             "false. Add model_config = ConfigDict(extra=\"forbid\") to the class.", see=STRUCTURED)
    fmt = getattr(module, "ANSWER_FORMAT", None)
    if not isinstance(fmt, dict):
        fail("ANSWER_FORMAT is still None. Replace it with the response_format that asks for an "
             "Answer: {\"type\": \"json_schema\", \"json_schema\": {\"name\": \"Answer\", "
             "\"strict\": True, \"schema\": Answer.model_json_schema()}}.", see=TASK2)
    inner = fmt.get("json_schema") if fmt.get("type") == "json_schema" else None
    if not isinstance(inner, dict) or inner.get("strict") is not True:
        fail(f"ANSWER_FORMAT is {fmt!r:.200}: it should have \"type\": \"json_schema\", and in "
             "\"json_schema\", \"strict\": True, so the model must follow the schema.",
             see=STRUCTURED)
    if inner.get("schema") != schema or not inner.get("name"):
        fail("ANSWER_FORMAT's json_schema should have a \"name\" (like \"Answer\") and "
             "\"schema\": Answer.model_json_schema(), the schema of your Answer model.",
             see=STRUCTURED)


def test_chat_structured():
    """chat_structured() asks for an Answer, parses it, and raises for a refusal and a cut-off"""
    module = pipeline()
    chat = function(module, "chat_structured")
    with session() as (llm, client, idx, settings):
        chunks = [c for c in idx["chunks"] if c["id"] in UNDO_CHUNKS]
        messages = module.messages_for(UNDO, chunks)
        got = run("chat_structured(client, model, messages)", chat, client, settings["model"],
                  messages)
        sent = chats(llm)
        if not isinstance(got, tuple) or len(got) != 2:
            fail("chat_structured() should give back two things: return parsed, reply.", see=TASK2)
        parsed, reply = got
        if not isinstance(parsed, answer_model(module)):
            fail(f"chat_structured()'s first value is {type(parsed).__name__}, not an Answer. "
                 "Parse the reply's content: Answer.model_validate_json(content).", see=TASK2)
        if not isinstance(reply, dict) or "choices" not in reply:
            fail("chat_structured()'s second value should be the whole reply, as parsed JSON.",
                 see=TASK2)
        if len(sent) != 1 or sent[0].get("response_format") != module.ANSWER_FORMAT:
            fail("chat_structured() should send one request with response_format=ANSWER_FORMAT "
                 "(through send(), which retries a 429).", see=TASK2)
        if sent[0].get("tools"):
            fail("chat_structured() sent tools too. An answer request offers no tools: that's "
                 "chat_tools() (Task 5).", see=STRUCTURED)
        for question, error, why in ((REFUSED_Q, "RefusalError", "a refusal"),
                                     (CUT_OFF_Q, "CutOffError", "a reply cut off by the token limit")):
            try:
                chat(client, settings["model"], module.messages_for(question, chunks))
            except getattr(module, error):
                continue
            except NotImplementedError:
                raise
            except Exception as exc:  # noqa: BLE001
                fail(f"For {why}, chat_structured() raised {type(exc).__name__}: {str(exc)[:200]}. "
                     f"It should raise {error}: check "
                     + ("message.get(\"refusal\")" if error == "RefusalError"
                        else "choice[\"finish_reason\"] == \"length\"")
                     + " before you parse the content.", see=STRUCTURED)
            fail(f"For {why}, chat_structured() raised nothing. It should raise {error}, so "
                 "answer() can say so instead of showing half an answer or none.", see=STRUCTURED)


def test_scope():
    """scope() keeps only the citations of chunks that were retrieved, in order, each once"""
    module = pipeline()
    scope = function(module, "scope")
    chunks = [{"id": "git-undo#8"}, {"id": "git-undo#9"}]
    got = run("scope(citations, chunks)", scope, ["git-undo#9", "python-errors#99", "git-undo#9",
                                                  "git-undo#8"], chunks)
    if got != ["git-undo#9", "git-undo#8"]:
        fail(f"scope([\"git-undo#9\", \"python-errors#99\", \"git-undo#9\", \"git-undo#8\"], "
             f"<chunks git-undo#8 and git-undo#9>) gave {got!r}, but it should be [\"git-undo#9\", "
             "\"git-undo#8\"]: keep a citation only if a chunk has that id, in the order cited, "
             "each once.", see=STRUCTURED)


EXPECTED = {  # what the structured answers cite, after scope(), with no routing
    "e01": ["git-commits#7"], "e02": ["git-branches#11"], "e05": ["git-undo#8", "git-undo#9"],
    "e13": ["python-errors#6"], "e14": ["python-errors#8", "python-errors#13"],
}


def test_answer_with_structured():
    """answer() with "structured" answers in the schema, scopes its citations and survives errors"""
    module = pipeline()
    rows = {row["id"]: row for row in evalset()}
    with session() as bits:
        llm = bits[0]
        for case, want in EXPECTED.items():
            result = ask(module, bits, rows[case]["question"], ("structured",))
            if result["citations"] != want:
                extra = (" The reply also cites python-errors#5, which wasn't retrieved: "
                         "scope(parsed.citations, chunks) drops it." if case == "e13" else "")
                fail(f"answer({rows[case]['question']!r}, (\"structured\",)) cites "
                     f"{result['citations']}, but it should be {want}.{extra} Take the "
                     "citations from the parsed Answer, through scope().", see=STRUCTURED)
        if result["confidence"] != "high" or result["lesson"] != "python-errors":
            fail("With \"structured\", answer() should copy the Answer's confidence and lesson into "
                 f"the result: got confidence {result['confidence']!r} and lesson "
                 f"{result['lesson']!r}.", see=TASK2)
        if len(structured(llm)) != len(EXPECTED) or len(chats(llm)) != len(EXPECTED):
            fail("With \"structured\", each answer should be one request with ANSWER_FORMAT, "
                 "through chat_structured().", see=TASK2)
        expect_never_both(llm, TASK2)
        cut = ask(module, bits, CUT_OFF_Q, ("structured",))
        if cut["answer"] != module.CUT_OFF or cut["citations"]:
            fail(f"For a reply cut off by the token limit, answer() gave {cut['answer'][:100]!r}. "
                 "Catch CutOffError and answer CUT_OFF, with no citations.", see=STRUCTURED)
        refused = ask(module, bits, REFUSED_Q, ("structured",))
        if not refused["answer"].startswith("I can't help") or refused["citations"]:
            fail(f"For a refusal, answer() gave {refused['answer'][:100]!r}. Catch RefusalError "
                 "and answer with its text, str(err), and no citations.", see=STRUCTURED)
        llm.clear()
        off = ask(module, bits, PIZZA, ("structured",))
        if chats(llm) or off["answer"] != assistant().NO_ANSWER:
            fail("With \"structured\" on, an off-topic question should still get "
                 "assistant.NO_ANSWER with no model call.", see=TASK2)
        plain = ask(module, bits, KEYERROR)
        if not isinstance(plain["answer"], str) or ids(plain["chunks"])[0] != "python-errors#6":
            fail("With no features, answer() should still work as in Task 1.", see=TASK2)
