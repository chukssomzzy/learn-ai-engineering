"""Shared helpers for this module's task checks (not a test file itself).

Every check runs the course's fake model server (course.fake_llm, with this module's
fake_llm.json) on a free port of 127.0.0.1, and hands the learner's functions an httpx client
that points at it. Nothing goes on the internet, and no real model is ever called: before the
learner's file loads, the LLM_* settings are pointed at the fake, so a .env that names a real
provider can't send anything anywhere. The checks judge what the learner's code SENT (the
request bodies the fake recorded) and what it made of the recorded replies.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import re
from pathlib import Path

from course.fake_llm import strict_schema_problem
from course.testing import FriendlyFailure, fail, fake_llm, load_solution, slug

# The learner's file reads these when it loads (load_dotenv never overrides a variable that's
# already set). Port 9 has nothing listening: code that ignores the client it's given and makes
# its own fails straight away instead of reaching a real provider from a learner's .env.
DEAD_URL = "http://127.0.0.1:9/v1"
KEY = "course-test-key"
os.environ["LLM_BASE_URL"] = DEAD_URL
os.environ["LLM_API_KEY"] = KEY
os.environ["LLM_MODEL"] = "course-model"

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None
try:
    import pydantic
except ImportError:
    pydantic = None

# Lesson anchors
SETUP = "lesson.md#set-up-env-and-the-fake-model"
ASK_JSON = "lesson.md#asking-for-json-in-the-prompt"
SCHEMAS = "lesson.md#json-schema-describing-the-shape"
PARSING = "lesson.md#from-a-pydantic-model-to-a-schema-and-back"
ENFORCED = "lesson.md#schema-enforced-output-response_format"
STRICT = "lesson.md#strict-compatible-schemas"
CUT_OFF = "lesson.md#replies-cut-off-by-the-token-limit"
REFUSALS = "lesson.md#refusals"
RETRY = "lesson.md#retrying-invalid-output-the-fallback"
MISSING = "lesson.md#missing-and-made-up-values"
MESSAGES_API = "lesson.md#the-same-schema-in-another-providers-shape"
KEYS = "lesson.md#keeping-your-key-out-of-git"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-extract-one-field"
TASK2 = "lesson.md#task-2-a-full-pydantic-model"
TASK3 = "lesson.md#task-3-send-the-pydantic-schema-as-response_format"
TASK4 = "lesson.md#task-4-detect-a-cut-off-reply-and-a-refusal"
TASK5 = "lesson.md#task-5-retry-on-invalid-json-as-the-fallback"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-handle-missing-fields"
TASK8 = "lesson.md#task-8-send-the-same-schema-in-a-second-providers-shape"

# What the fake model answers for each sample email (see fake_llm.json).
EXPECTED = {
    "ADA": {"sender_name": "Ada Lovelace", "order_id": "A-1042", "category": "refund", "urgent": False},
    "GRACE": {"sender_name": "Grace Hopper", "order_id": "B-2001", "category": "delivery", "urgent": True},
    "LINUS": {"sender_name": "Linus", "order_id": None, "category": "account", "urgent": False},
    "AWAY": {"sender_name": None, "order_id": None, "category": "other", "urgent": False},
    "JOAN": {"sender_name": "Joan Clarke", "order_id": "A-1000", "category": "refund", "urgent": True},
}
FIELD_NAMES = ["sender_name", "order_id", "category", "urgent"]
FIELD_TYPES = {"sender_name": "str | None", "order_id": "str | None",
               "category": 'Literal["refund", "delivery", "account", "other"]', "urgent": "bool"}


def type_advice(err):
    """'Write urgent: bool.' for each field a ValidationError names."""
    fields = []
    for problem in err.errors():
        name = problem["loc"][0] if problem["loc"] else None
        if name in FIELD_TYPES and name not in fields:
            fields.append(name)
    if not fields:
        return "Compare each field's type with the lesson's."
    return " ".join(f"Write {name}: {FIELD_TYPES[name]}." for name in fields)
CATEGORIES = ["refund", "delivery", "account", "other"]

CLASSES = {
    "EmailFields": ("Task 2", TASK2), "ExtractionError": ("Task 4", TASK4),
    "CutOffError": ("Task 4", TASK4), "RefusalError": ("Task 4", TASK4),
}
TASK_OF = {
    "extract_order_id": ("Task 1", TASK1), "extract_fields": ("Task 2", TASK2),
    "response_format_for": ("Task 3", TASK3), "content_of": ("Task 4", TASK4),
    "extract_with_retries": ("Task 5", TASK5), "missing_fields": ("Task 7", TASK7),
    "extract_via_messages": ("Task 8", TASK8),
}
GIVEN = ("ORDER_ID_PROMPT", "FIELDS_PROMPT", "MODEL", "BASIC_MODEL", "ANTHROPIC_VERSION",
         "post_chat", "make_client", "ModelAPIError", "ADA", "GRACE", "LINUS", "AWAY", "JOAN",
         "MARGARET", "MALLORY")


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load solution.py fresh, explaining a missing package (or a missing given name) clearly."""
    for name, package in (("httpx", httpx), ("pydantic", pydantic)):
        if package is None:
            fail(f"{name} isn't installed in the course's environment. In the terminal, in the "
                 "course folder, run `uv sync`, then check again.", see=SETUP)
    try:
        module = load_solution("solution.py")
    except FriendlyFailure as failure:
        m = re.search(r"No module named '(\w+)'", failure.friendly)
        if m:
            fail(f"Your file crashed while loading: No module named '{m.group(1)}'. In the course "
                 "folder run `uv sync`, and run your code with `uv run python ...`: plain "
                 "`python` may not see the course's packages.", see=SETUP)
        raise
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your file has no {name}, which the starter file gives you. Put it back as it "
                 "was: copy it from modules/llm-structured-output/starter/solution.py.",
                 see=PROJECT)
    return module


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    return Path(path).read_text() if path else ""


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             "from the starter file, spelled exactly like that.", see=FUNCTIONS)
    return func


def get_class(module, name):
    """The learner's class called `name`, with a clear message if it's missing."""
    cls = getattr(module, name, None)
    task, see = CLASSES[name]
    if cls is None:
        if re.search(rf"^[ \t]+class {name}\b", source_of(module), re.MULTILINE):
            fail(f"Your file has `class {name}` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `class {name}` to the very left edge of the line.",
                 see=see)
        fail(f"I can't find a class called {name} in your file. {task} asks you to write it. If you "
             f"have, check the spelling (capital letters included) of the `class {name}` line.",
             see=see)
    if not isinstance(cls, type):
        fail(f"{name} should be a class, but in your file it's {cls!r}. Write it with "
             f"`class {name}`.", see=see)
    return cls


def email_fields(module):
    """The learner's EmailFields: a Pydantic model."""
    cls = get_class(module, "EmailFields")
    if not issubclass(cls, pydantic.BaseModel):
        fail("EmailFields must be a Pydantic model, so that it can check the model's JSON. Put "
             "BaseModel in its brackets: class EmailFields(BaseModel):", see=PARSING)
    return cls


def error_classes(module):
    """ExtractionError, CutOffError and RefusalError, checked."""
    base = get_class(module, "ExtractionError")
    cut = get_class(module, "CutOffError")
    refused = get_class(module, "RefusalError")
    if not issubclass(base, Exception) or base.__name__ != "ExtractionError":
        fail("ExtractionError must be an error class of its own: class ExtractionError(Exception):",
             see=TASK4)
    for cls, name in ((cut, "CutOffError"), (refused, "RefusalError")):
        if cls is base or cls.__name__ != name:
            fail(f"{name} must be its own class: class {name}(ExtractionError):", see=TASK4)
        if not issubclass(cls, base):
            fail(f"{name} must be a kind of ExtractionError, so that `except ExtractionError:` "
                 f"catches it too. Put ExtractionError in its brackets: class {name}(ExtractionError):",
                 see=TASK4)
    if cut is refused or issubclass(cut, refused) or issubclass(refused, cut):
        fail("CutOffError and RefusalError are two different problems: give each one "
             "ExtractionError (not each other) in its brackets.", see=TASK4)
    return base, cut, refused


# ---------------------------------------------------------------------------------------------
# The fake model


@contextlib.contextmanager
def model_server(**kwargs):
    """The fake model server and a client for it, as make_client() would make one."""
    with fake_llm(**kwargs) as llm:
        with httpx.Client(base_url=llm.base_url, headers={"Authorization": f"Bearer {KEY}"},
                          timeout=10) as client:
            yield llm, client


def sent_since(llm, before):
    return llm.model_requests[before:]


def nothing_sent(what):
    fail(f"{what} didn't send anything to the fake model the checks gave it. Send the request "
         "through the client you were given: post_chat(client, body). (make_client() inside your "
         "function would go to the address in your .env instead.)", see=PROJECT)


def system_text(messages):
    return "\n".join(str(m.get("content")) for m in messages
                     if isinstance(m, dict) and m.get("role") in ("system", "developer"))


def check_messages(what, body, prompt_name, prompt, email, see):
    """body["messages"] is [system prompt, the email as the user message]."""
    messages = body.get("messages")
    if not isinstance(messages, list) or len(messages) < 2:
        fail(f"{what} sent messages={messages!r}. Send two: the system prompt, then the email: "
             f"[{{\"role\": \"system\", \"content\": {prompt_name}}}, "
             "{\"role\": \"user\", \"content\": email}].", see=see)
    first, last = messages[0], messages[-1]
    if not (isinstance(first, dict) and first.get("role") in ("system", "developer")):
        fail(f"{what} sent {first!r} first. The first message is the system prompt: "
             f"{{\"role\": \"system\", \"content\": {prompt_name}}}.", see=see)
    if first.get("content") != prompt:
        if first.get("content") in (prompt_name, f"{{{prompt_name}}}"):
            fail(f"{what} sent the words {first.get('content')!r} as the system prompt, not the "
                 f"prompt itself. Write the name without quotes: \"content\": {prompt_name}.", see=see)
        fail(f"{what} sent a system prompt that isn't {prompt_name}: {str(first.get('content'))[:120]!r}. "
             f"Use {prompt_name} as the starter gives it: the fake model knows that prompt.", see=see)
    if last != {"role": "user", "content": email}:
        fail(f"{what} sent {str(last)[:160]} as its last message. Send the email itself, as it is, "
             "as the user message: {\"role\": \"user\", \"content\": email}.", see=see)


# ---------------------------------------------------------------------------------------------
# Calling the learner's code


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def not_written(what, exc):
    where = raised_in(exc) or ""
    task, see = TASK_OF.get(where, ("", PROJECT))
    if where and not what.startswith(where + "("):
        fail(f"{what} uses {where}(), which isn't written yet. Write {where}() first ({task}): "
             "replace its `raise NotImplementedError` line with your code.", see=see)
    fail(f"{where or what}() isn't written yet. Replace its `raise NotImplementedError` line with "
         f"your code{' (' + task + ')' if task else ''}.", see=see)


def attempt(what, func, *args, **kwargs):
    """Call func. Returns (value, error, printed): exactly one of value/error is set."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            value = func(*args, **kwargs)
    except NotImplementedError as exc:
        not_written(what, exc)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, judged by the caller
        return None, exc, out.getvalue().strip()
    return value, None, out.getvalue().strip()


def is_validation_error(exc):
    return pydantic is not None and isinstance(exc, pydantic.ValidationError)


def api_error_advice(text):
    """What to do about an error the fake model answered with (the text ModelAPIError carries)."""
    if "not supported with this model" in text:
        return ("course-basic, like many models, has no schema support, so it refuses "
                "response_format. extract_with_retries must not send response_format: only "
                "\"model\" and \"messages\".", RETRY)
    if "Invalid schema for response_format" in text and "additionalProperties" in text:
        return ("The schema you sent lets the model add keys of its own, and strict mode doesn't "
                "allow that. Add model_config = ConfigDict(extra=\"forbid\") as the first line "
                "inside class EmailFields: the schema then says \"additionalProperties\": false.",
                STRICT)
    if "Invalid schema for response_format" in text and "'required'" in text:
        m = re.search(r"Missing '(\w+)'", text)
        field = m.group(1) if m else "a field"
        return (f"In strict mode every field is required, but {field} isn't, because it has a "
                f"default (like = None). Remove the default: write {field}: str | None, with "
                "nothing after it. The model then always sends the key, with null when there's "
                "no value.", STRICT)
    if "json_schema.name" in text:
        return ("The name in json_schema may only use letters, digits, _ and -, up to 64 of them. "
                "model_class.__name__ is a good name.", TASK3)
    if "response_format.json_schema" in text or "Invalid 'response_format'" in text:
        return ("response_format is {\"type\": \"json_schema\", \"json_schema\": {\"name\": ..., "
                "\"strict\": True, \"schema\": ...}}: check each key's spelling.", ENFORCED)
    if "Unknown request URL" in text:
        return ("The request went to a path the API doesn't have. Chat completions go through "
                "post_chat(client, body); an Anthropic-style request goes to \"/v1/messages\" on "
                "the base_url you were given (it has no /v1 at its end).", MESSAGES_API)
    if "no_matching_rule" in text or "has no reply for this request" in text:
        return ("The fake model didn't recognise the request. It knows the starter's prompts and "
                "sample emails: send the prompt from the starter as the system message and the "
                "email, unchanged, as the user message.", PROJECT)
    if "API key" in text or "x-api-key" in text or " 401" in text:
        return ("The fake model didn't get the key. Send the request through the client you were "
                "given (post_chat(client, body)): it already has the key.", PROJECT)
    if "does not exist" in text:
        return ("Send \"model\": MODEL (or the model you were given), as the starter's MODEL "
                "constant says.", PROJECT)
    if "Missing required parameter: 'messages'" in text or "you must provide a model" in text:
        return ("Every request needs \"model\" and \"messages\" in its body.", ASK_JSON)
    if "parse the JSON body" in text:
        return ("Send the body with post_chat(client, body), which sends it as JSON.", ASK_JSON)
    return ("Read the API's explanation in the message above: it says what was wrong with the "
            "request.", READING)


def explain_crash(what, exc, see=READING):
    """Fail with the best explanation of an error the learner's code raised by accident."""
    message = str(exc)
    head = f"{what} crashed with {type(exc).__name__}: {message}\n"

    if type(exc).__name__ == "ModelAPIError":
        advice, where = api_error_advice(message)
        fail(head + advice, see=where)
    if type(exc).__name__ == "RefusalError":
        fail(head + "The model didn't refuse this one: its \"refusal\" is null (None). The key is "
             "there in every reply, so test its value, not whether it's there: "
             "if message.get(\"refusal\"):", see=REFUSALS)
    if type(exc).__name__ == "CutOffError":
        fail(head + "This reply wasn't cut off: its finish_reason is \"stop\". Raise CutOffError "
             "only when choice[\"finish_reason\"] == \"length\".", see=CUT_OFF)
    if httpx is not None and isinstance(exc, httpx.ConnectError):
        fail(head + "Your code tried to reach a server that isn't the one the checks gave it. Send "
             "every request through the client you were given, post_chat(client, body): don't "
             "make a client of your own with make_client() or httpx.Client(...) in it.",
             see=PROJECT)
    if httpx is not None and isinstance(exc, httpx.HTTPStatusError):
        fail(head + "Send the request with post_chat(client, body), the starter's function: it "
             "turns an error status into a ModelAPIError with the API's explanation.", see=PROJECT)
    if isinstance(exc, TypeError) and "Object of type method is not JSON serializable" in message:
        fail(head + "You sent the method model_json_schema itself, not what it gives back. Call "
             "it, with the brackets: model_class.model_json_schema().", see=ENFORCED)
    if isinstance(exc, UnboundLocalError):
        fail(head + "A line used a variable before any line gave it a value. If it's err: Python "
             "forgets that name when its `except ... as err:` block ends, so use err only "
             "inside the except block.", see=RETRY)
    if isinstance(exc, TypeError) and "is not JSON serializable" in message:
        fail(head + "Something in the body isn't plain data. A Pydantic class can't go in a JSON "
             "body: send its schema, model_class.model_json_schema(), a dictionary.", see=ENFORCED)
    if is_validation_error(exc):
        if "json_invalid" in message or "Invalid JSON" in message:
            fail(head + "The text you gave Pydantic isn't JSON. Give model_validate_json the "
                 "message's content: reply[\"choices\"][0][\"message\"][\"content\"].", see=PARSING)
        fail(head + "The model's JSON didn't fit your EmailFields. " + type_advice(exc), see=TASK2)
    if isinstance(exc, json.JSONDecodeError):
        fail(head + "json.loads() was given text that isn't JSON. Give it the message's content: "
             "reply[\"choices\"][0][\"message\"][\"content\"].", see=ASK_JSON)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else ""
        if key in ("choices", "message", "content", "finish_reason"):
            fail(head + "The text is deep inside the reply: reply[\"choices\"][0][\"message\"]"
                 "[\"content\"]. \"choices\" is a list, so [0] picks its first item.", see=ASK_JSON)
        if key == "order_id":
            fail(head + "The model's JSON has no \"order_id\". Is the system prompt "
                 "ORDER_ID_PROMPT?", see=TASK1)
        fail(head + "Print the reply (print(reply)) at the prompt and follow its keys.", see=ASK_JSON)
    if isinstance(exc, TypeError):
        if "string indices must be integers" in message:
            fail(head + "That's text, not a dictionary. post_chat() gives back the reply as a "
                 "dictionary: reply[\"choices\"][0][\"message\"][\"content\"].", see=ASK_JSON)
        if "list indices must be integers" in message:
            fail(head + "\"choices\" is a list: pick its first item with [0] before "
                 "[\"message\"]: reply[\"choices\"][0][\"message\"].", see=ASK_JSON)
        if "NoneType" in message:
            fail(head + "Something you read was None. A refused reply has \"content\": null: "
                 "check message.get(\"refusal\") before you read the content (Task 4).",
                 see=REFUSALS)
        if "takes" in message and "positional argument" in message:
            fail(head + "Keep each def line as the starter has it: the checks call your functions "
                 "that way.", see=FUNCTIONS)
        if "the JSON object must be str" in message:
            fail(head + "json.loads() wants the text, not the whole reply: "
                 "json.loads(reply[\"choices\"][0][\"message\"][\"content\"]).", see=ASK_JSON)
    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        owner, attr = (m.group(1), m.group(2)) if m else ("", "")
        if owner == "dict":
            fail(head + f"The reply is a dictionary: reach its parts with square brackets, "
                 f"[\"{attr}\"], not with a dot.", see=ASK_JSON)
        if owner == "str" and attr.startswith("model_"):
            fail(head + f"Call {attr} on the class, not on the text: "
                 f"EmailFields.{attr}(content).", see=PARSING)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in CLASSES:
            task, where = CLASSES[name]
            fail(head + f"There's no {name} in your file yet: {task} asks you to write it.",
                 see=where)
        if name in ("ValidationError", "ConfigDict", "BaseModel", "Literal", "json", "httpx"):
            fail(head + f"Keep the starter's imports at the top of the file: {name} comes from "
                 "there.", see=PROJECT)
    fail(head + f"Try the same call yourself: start the fake model, then run `uv run python -i "
         f"work/{slug()}/solution.py` and make the same call. Read the error from the bottom up.",
         see=see)


def show_none(what, printed, should, see=FUNCTIONS):
    if printed:
        fail(f"{what} printed {printed[:200]!r} and gave back None. It should RETURN {should}: "
             "print() only shows text on the screen.", see=see)
    fail(f"{what} gave back None, which means no `return` line ran. It should return {should}.",
         see=see)


def expect_fields(module, what, got, printed, name, see=TASK2):
    """got must be the learner's EmailFields, with the values the fake model sent for `name`."""
    want = EXPECTED[name]
    cls = email_fields(module)
    if got is None:
        show_none(what, printed, f"an EmailFields, like EmailFields(**{want!r})", see=see)
    if isinstance(got, dict):
        fail(f"{what} gave back the dictionary {got!r}. Give back an EmailFields: "
             "EmailFields.model_validate_json(content) reads the JSON text and checks it in one "
             "step.", see=PARSING)
    if isinstance(got, str):
        fail(f"{what} gave back the text {got[:120]!r}. Turn it into an EmailFields: "
             "return EmailFields.model_validate_json(content).", see=PARSING)
    if not isinstance(got, cls):
        fail(f"{what} gave back {got!r}. It should give back an EmailFields.", see=see)
    if got.model_dump() != want:
        fail(f"{what} gave back {got!r}, but the model sent {json.dumps(want)}. Return what "
             "EmailFields.model_validate_json(content) gives you, unchanged.", see=see)


def expect_raised(what, value, error, printed, should, see):
    """The call should have raised: explain a value, a print or a returned error instead."""
    if error is not None:
        return error
    if isinstance(value, BaseException):
        fail(f"{what} gave back the error {type(value).__name__}({str(value)!r}) instead of "
             f"raising it. Write raise, not return: it should {should}.", see=see)
    if printed:
        fail(f"{what} printed {printed[:200]!r} and carried on. It should {should}. print() only "
             "shows text: the code that called it never finds out something went wrong.", see=see)
    if value is None:
        fail(f"{what} gave back None instead of raising an error. It should {should}.", see=see)
    fail(f"{what} gave back {value!r}, but it should {should}.", see=see)


# ---------------------------------------------------------------------------------------------
# Catching too much


def catch_all_handlers(module, function):
    """Lines in `function` that catch everything: bare except:, except Exception/BaseException."""
    try:
        tree = ast.parse(source_of(module))
    except SyntaxError:
        return []
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == function:
            for handler in ast.walk(node):
                if not isinstance(handler, ast.ExceptHandler):
                    continue
                types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
                broad = ("Exception", "BaseException", "ValueError")
                if any(t is None or (isinstance(t, ast.Name) and t.id in broad)
                       or (isinstance(t, ast.Attribute) and t.attr in broad)
                       for t in types):
                    lines.append(handler.lineno)
    return lines


def catch_all_not_allowed(module, function, expected, see):
    lines = catch_all_handlers(module, function)
    if lines:
        fail(f"Your {function} catches too much on line {', '.join(map(str, lines))} (a bare "
             "except:, except Exception: or except ValueError:). It would also catch a bug in "
             f"your code, or a refusal, and treat it as bad JSON. Catch only {expected}.", see=see)


def strict_advice(problem):
    """What to change in EmailFields for a problem strict_schema_problem found."""
    if "additionalProperties" in problem:
        return ("Add model_config = ConfigDict(extra=\"forbid\") as the first line inside class "
                "EmailFields: the schema then says \"additionalProperties\": false.")
    m = re.search(r"Missing '(\w+)'", problem)
    field = m.group(1) if m else "a field"
    return (f"{field} isn't in the schema's \"required\" list, because it has a default (like "
            f"= None or = False). Remove the default: in strict mode every field is required, "
            "and a value that may be missing is written str | None, with nothing after it.")
