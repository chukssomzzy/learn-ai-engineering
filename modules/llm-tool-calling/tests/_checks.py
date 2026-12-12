"""Shared helpers for this module's task checks (not a test file itself).

Every check runs the course's fake model server (src/course/fake_llm.py, with this module's
fake_llm.json) on a free port, and calls the learner's functions with a client that points at
it. Nothing goes on the internet, and no real model is ever called. The server records every
request, so the checks judge the conversation the learner's code actually SENT: the ids, the
order of the tool messages, and what is in them.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
from dataclasses import dataclass, field

from course.testing import FriendlyFailure, fail, fake_llm, load_solution

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None

FILE = "planner.py"
KEY = "course-test-key"
MODEL = "course-model"
REQUEST_LIMIT = 15  # more model requests than any question needs: the loop is running away

# Lesson anchors
WHAT = "lesson.md#what-tool-calling-is"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
DEFINE = "lesson.md#defining-a-tool"
SCHEMA = "lesson.md#json-schema-for-the-parameters"
SENDING = "lesson.md#sending-tools-with-a-request"
RUNNING = "lesson.md#running-the-tool"
RESULT = "lesson.md#sending-the-result-back"
THE_400 = "lesson.md#answer-every-call-or-get-a-400"
CHOOSING = "lesson.md#choosing-between-tools"
LOOP = "lesson.md#the-tool-loop"
SEVERAL = "lesson.md#several-tool-calls-in-one-turn"
CHOICE = "lesson.md#tool_choice-and-parallel_tool_calls"
FAILURES = "lesson.md#when-a-tool-call-fails"
BAD_ARGS = "lesson.md#bad-arguments"
RAISES = "lesson.md#a-tool-that-raises"
IN_A_ROW = "lesson.md#stop-after-n-failures-in-a-row"
SAFETY = "lesson.md#safety-allowlist-and-validate"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-answer-with-one-tool"
TASK2 = "lesson.md#task-2-let-the-model-pick-between-two-tools"
TASK3 = "lesson.md#task-3-loop-until-the-model-answers"
TASK4 = "lesson.md#task-4-answer-several-tool-calls-in-one-turn"
TASK5 = "lesson.md#task-5-send-failures-back-as-error-results"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-refuse-unsafe-tool-calls"

# The questions, and what the fake model answers in the end (modules/llm-tool-calling/fake_llm.json).
HELLO = "Hello!"
HELLO_ANSWER = "Hi! I'm your study planner. Ask me when an exam is, or to add a study session."
GIT = "When is my git exam?"
GIT_ANSWER = "Your git exam is on Monday 11 January 2027."
PYTHON = "When is my python exam?"
PYTHON_ANSWER = "Your python exam is on Friday 15 January 2027."
ADD_SQL = "Add 2 hours of SQL on Friday."
ADD_SQL_ANSWER = "Done: 2 hours of SQL on Friday."
DAY_BEFORE = "Book 3 hours of python the day before my exam."
DAY_BEFORE_ANSWER = ("Booked: 3 hours of python on Thursday, the day before your exam on Friday 15 "
                     "January 2027.")
AGAIN = "Check my git exam date again and again."
TWO_EXAMS = "When are my git and SQL exams?"
TWO_EXAMS_ANSWER = ("Your git exam is on Monday 11 January, and your SQL exam is on Wednesday 20 "
                    "January 2027.")
THREE = "Add 1 hour of git on Monday and 2 hours of SQL on Tuesday, then tell me when my SQL exam is."
THREE_ANSWER = ("Added 1 hour of git on Monday and 2 hours of SQL on Tuesday. Your SQL exam is on "
                "Wednesday 20 January 2027.")
CHEMISTRY = "When is my chemistry exam?"
CHEMISTRY_ANSWER = "You have no chemistry exam: your courses are git, python and SQL."
LOTS = "Add lots of SQL on Saturday."
LOTS_ANSWER = "I added 2 hours of SQL on Saturday."
CUT = "Book 2 hours of git on Sunday."
CUT_ANSWER = "Booked 2 hours of git on Sunday."
WEATHER = "Will it be sunny on Sunday?"
WEATHER_ANSWER = "I can't check the weather. I can look up exam dates and add study sessions."
BIOLOGY = "When is my biology exam?"
MESSY = "Sort out my messy week."
MESSY_ANSWER = "Your week is messy, but your git exam is on Monday 11 January 2027."
SQUEEZE = "Squeeze in 2 hours of python on Wednesday."
SQUEEZE_ADDED = "Added 2 hours of python on Wednesday."
SQUEEZE_REFUSED = "I couldn't add that session: changing your plan isn't allowed here."
LONG = "Add 12 hours of python on Saturday."
LONG_REFUSED = "12 hours is too long for one day: the most is 8. Shall I split it over two days?"

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

# Which task each piece of the learner's file belongs to, for "not written yet" messages.
OWNER = {"ask": ("Task 1", TASK1), "run_tool": ("Task 2", TASK2)}
NAMES = {
    "EXAM_DATE_TOOL": ("Task 1", TASK1, "the definition of the get_exam_date tool"),
    "ADD_SESSION_TOOL": ("Task 2", TASK2, "the definition of the add_session tool"),
    "TOOLS": ("Task 2", TASK2, "a list of both tool definitions: [EXAM_DATE_TOOL, ADD_SESSION_TOOL]"),
    "FUNCTIONS": ("Task 2", TASK2, "a dictionary from each tool's name to its Python function"),
    "ARGS": ("Task 5", TASK5, "a dictionary from each tool's name to its Pydantic model"),
    "ExamDateArgs": ("Task 5", TASK5, "a Pydantic model for get_exam_date's arguments"),
    "AddSessionArgs": ("Task 5", TASK5, "a Pydantic model for add_session's arguments"),
}
GIVEN = ("PlannerError", "ToolError", "chat", "describe", "get_exam_date", "add_session", "EXAMS",
         "PLAN", "SYSTEM", "MAX_STEPS", "MAX_FAILURES")


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load planner.py fresh, explaining a missing package clearly."""
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=FAKE)
    try:
        module = load_solution(FILE)
    except FriendlyFailure as failure:
        m = re.search(r"No module named '(\w+)'", failure.friendly)
        if m:
            fail(f"Your file crashed while loading: No module named '{m.group(1)}'. In the course "
                 "folder run `uv sync`, and run your code with `uv run python ...`.", see=FAKE)
        raise
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your planner.py has no {name}. It came with the starter file: keep it as it was. "
                 "(To get the starter back, copy it from modules/llm-tool-calling/starter/planner.py.)",
                 see=PROJECT)
    return module


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    try:
        return open(path).read() if path else ""
    except OSError:
        return ""


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             "from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def get_value(module, name):
    """A name the learner fills in (EXAM_DATE_TOOL, TOOLS, ARGS...), with a clear message if not."""
    task, see, what = NAMES[name]
    if not hasattr(module, name):
        fail(f"I can't find {name} in your file. {task} asks you to write it: {what}. Write it at "
             "the very left edge of a line, spelled exactly like that.", see=see)
    value = getattr(module, name)
    if value is None:
        fail(f"{name} is still None. {task} asks you to replace None with {what}.", see=see)
    return value


# ---------------------------------------------------------------------------------------------
# Tool definitions


def check_tool(tool, var, name, params, see):
    """tool must be a Chat Completions function tool called `name`, with these parameters.

    params: {property: JSON Schema type}. A list as the type means an enum of strings.
    """
    shape = ('{"type": "function", "function": {"name": ..., "description": ..., '
             '"parameters": {...}}}')
    if not isinstance(tool, dict):
        fail(f"{var} should be a dictionary, {shape}, but it's {tool!r:.120}.", see=DEFINE)
    if "function" not in tool and "name" in tool:
        fail(f"{var} has \"name\" at the top. In Chat Completions, the name, description and "
             f"parameters go INSIDE \"function\": {shape}. (The flat shape is for OpenAI's other "
             "API, Responses.)", see=DEFINE)
    if tool.get("type") != "function":
        fail(f"{var} has \"type\": {tool.get('type')!r}. A tool you write in Python is "
             f"\"type\": \"function\": {shape}.", see=DEFINE)
    fn = tool.get("function")
    if not isinstance(fn, dict):
        fail(f"{var}[\"function\"] should be a dictionary with the name, the description and the "
             f"parameters, but it's {fn!r:.120}.", see=DEFINE)
    if fn.get("name") != name:
        fail(f"{var}'s name is {fn.get('name')!r}, but it should be \"{name}\": the name the model "
             "will ask for, and the one your code looks up.", see=DEFINE)
    description = fn.get("description")
    if not isinstance(description, str) or not description.strip():
        fail(f"{var} has no \"description\". Add one, one sentence, like \"Look up the date of the "
             "exam for one course.\": it's how the model knows when to use the tool.", see=DEFINE)
    parameters = fn.get("parameters")
    if not isinstance(parameters, dict):
        fail(f"{var} has no \"parameters\" dictionary inside \"function\". It's a JSON Schema: "
             "{\"type\": \"object\", \"properties\": {...}, \"required\": [...]}.", see=SCHEMA)
    if parameters.get("type") != "object":
        fail(f"{var}'s parameters have \"type\": {parameters.get('type')!r}. The arguments are "
             "always one JSON object: \"type\": \"object\".", see=SCHEMA)
    properties = parameters.get("properties")
    if not isinstance(properties, dict):
        fail(f"{var}'s parameters have no \"properties\": a dictionary with one entry per "
             "argument, like \"course\": {\"type\": \"string\"}.", see=SCHEMA)
    for prop, kind in params.items():
        spec = properties.get(prop)
        if spec is None:
            fail(f"{var}'s properties have no \"{prop}\". {name}() takes "
                 f"{', '.join(params)}: describe each one.", see=SCHEMA)
        if not isinstance(spec, dict):
            fail(f"\"{prop}\" in {var} should be a dictionary like {{\"type\": \"string\"}}, but it's "
                 f"{spec!r}.", see=SCHEMA)
        want = "string" if isinstance(kind, list) else kind
        if spec.get("type") != want:
            got = spec.get("type")
            note = ""
            if got in (str, int, float):
                note = f" Write JSON Schema's name for it, as text: \"{want}\", not Python's {got.__name__}."
            elif want == "integer" and got == "number":
                note = " Hours are whole numbers here: \"integer\" (\"number\" allows 1.5)."
            fail(f"\"{prop}\" in {var} has \"type\": {got!r}, but it should be \"{want}\".{note}",
                 see=SCHEMA)
        if isinstance(kind, list):
            enum = spec.get("enum")
            if not isinstance(enum, list) or sorted(map(str, enum)) != sorted(kind):
                fail(f"\"{prop}\" in {var} should list the only values it may take, with "
                     f"\"enum\": {', '.join(kind)}. You can write \"enum\": DAYS, the list at the "
                     f"top of the file. It has {enum!r}.", see=SCHEMA)
    extra = [p for p in properties if p not in params]
    if extra:
        fail(f"{var}'s properties have {', '.join(map(repr, extra))}, but {name}() only takes "
             f"{', '.join(params)}.", see=SCHEMA)
    required = parameters.get("required")
    if not isinstance(required, list) or sorted(map(str, required)) != sorted(params):
        fail(f"{var}'s parameters should say which arguments the model must always send: "
             f"\"required\": {json.dumps(list(params))}. It has {required!r}.", see=SCHEMA)
    try:
        json.dumps(tool)
    except (TypeError, ValueError) as err:
        fail(f"{var} can't be sent as JSON: {err}. Use only strings, numbers, True/False, lists and "
             "dictionaries in it.", see=SCHEMA)


def check_exam_tool(module):
    check_tool(get_value(module, "EXAM_DATE_TOOL"), "EXAM_DATE_TOOL", "get_exam_date",
               {"course": "string"}, TASK1)


def check_session_tool(module):
    check_tool(get_value(module, "ADD_SESSION_TOOL"), "ADD_SESSION_TOOL", "add_session",
               {"course": "string", "day": DAYS, "hours": "integer"}, TASK2)


def tool_names(tools):
    names = []
    for tool in tools or []:
        fn = tool.get("function") if isinstance(tool, dict) else None
        names.append(fn.get("name") if isinstance(fn, dict) else None)
    return names


# ---------------------------------------------------------------------------------------------
# Running the learner's code against the fake model


class Runaway(Exception):
    """Raised by the checks' own client when the learner's loop won't stop."""


@dataclass
class Run:
    what: str
    value: object = None
    error: BaseException | None = None
    printed: str = ""
    requests: list = field(default_factory=list)

    @property
    def bodies(self):
        return [r["body"] or {} for r in self.requests]

    @property
    def last_messages(self):
        """The conversation in the last request the server accepted."""
        ok = [r for r in self.requests if r["status"] == 200]
        return (ok[-1]["body"] or {}).get("messages", []) if ok else []

    @property
    def rules(self):
        return [r["rule"] for r in self.requests]


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def not_written(what, exc):
    where = raised_in(exc) or ""
    task, see = OWNER.get(where, ("", PROJECT))
    fail(f"{what} uses {where}(), which isn't written yet. Replace its `raise NotImplementedError` "
         f"line with your code{' (' + task + ')' if task else ''}.", see=see)


def call_learner(what, func, *args, **kwargs):
    """func(*args, **kwargs) -> (value, error, printed). A NotImplementedError is explained."""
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


def run_ask(module, question, **kwargs) -> Run:
    """ask(client, model, question, **kwargs) against a fresh fake model."""
    ask = get_function(module, "ask")
    shown = "".join(f", {k}={v!r}" for k, v in kwargs.items())
    run = Run(what=f"ask(client, model, {question!r}{shown})")
    with fake_llm(api_key=KEY) as llm:
        sent = []

        def count(request):
            sent.append(request)
            if len(sent) > REQUEST_LIMIT:
                raise Runaway()

        with httpx.Client(base_url=llm.base_url, timeout=10, event_hooks={"request": [count]},
                          headers={"Authorization": f"Bearer {KEY}"}) as client:
            run.value, run.error, run.printed = call_learner(run.what, ask, client, MODEL,
                                                             question, **kwargs)
        run.requests = list(llm.model_requests)
    return run


def is_planner_error(module, exc):
    return isinstance(exc, getattr(module, "PlannerError", ()))


def api_said(exc):
    """The model API's error message, when chat() raised a PlannerError for an error status."""
    m = re.match(r"the model API answered (\d+): (.*)", str(exc), re.DOTALL)
    if not m:
        return None, None
    try:
        message = json.loads(m.group(2))["error"]["message"]
    except (ValueError, KeyError, TypeError):
        message = m.group(2)
    return int(m.group(1)), message


# ---------------------------------------------------------------------------------------------
# Explaining what went wrong


def calls_of(message):
    calls = message.get("tool_calls") if isinstance(message, dict) else None
    return calls if isinstance(calls, list) else []


def ids_of(calls):
    return [c.get("id") if isinstance(c, dict) else None for c in calls]


def explain_400(run, message):
    """The fake model refused the conversation with a 400, as a real one would: say why."""
    bad = next((r for r in reversed(run.requests) if r["status"] == 400), None)
    messages = ((bad or {}).get("body") or {}).get("messages") or []
    head = f"{run.what}: the model API refused your conversation with 400: {message}\n"
    if "did not have response messages" in message:
        missing = message.rsplit(":", 1)[-1].strip()
        for i, msg in enumerate(messages):
            calls = calls_of(msg)
            if msg.get("role") != "assistant" or not calls:
                continue
            after = messages[i + 1:]
            answered = []
            for nxt in after:
                if not isinstance(nxt, dict) or nxt.get("role") != "tool":
                    break
                answered.append(nxt.get("tool_call_id"))
            if len(answered) == len(calls):
                continue
            nxt = after[len(answered)] if len(answered) < len(after) else None
            if nxt is not None:
                fail(head + f"After the assistant's message with {len(calls)} tool call(s), your "
                     f"code put a {nxt.get('role')!r} message before every call had its answer. "
                     "The tool messages must come straight after the assistant's message, one per "
                     "call, with nothing in between.", see=THE_400)
            if len(calls) > 1 and answered:
                fail(head + f"The model asked for {len(calls)} tools in one turn "
                     f"({', '.join(map(str, ids_of(calls)))}), and your code answered only "
                     f"{', '.join(map(str, answered))}. Answer every call, in order: "
                     "for call in message[\"tool_calls\"]: messages.append(run_tool(call)).",
                     see=SEVERAL)
            fail(head + "Your code sent the assistant's message with its tool_calls, but no tool "
                 f"message answering {missing}. After you append the assistant's message, append "
                 "one tool message per call: {\"role\": \"tool\", \"tool_call_id\": call[\"id\"], "
                 "\"content\": ...}.", see=THE_400)
        fail(head + "Every tool call needs its own tool message, straight after the assistant's "
             "message.", see=THE_400)
    if "must be a response to a preceding message with 'tool_calls'" in message:
        offered = []
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            if msg.get("role") == "assistant" and calls_of(msg):
                offered = ids_of(calls_of(msg))
            if msg.get("role") == "tool":
                if not offered:
                    fail(head + "Your conversation has a tool message, but no assistant message "
                         "with tool_calls before it. Append the model's message first, as it came: "
                         "messages.append(message), THEN the tool message.", see=RESULT)
                if msg.get("tool_call_id") not in offered:
                    fail(head + f"Your tool message has \"tool_call_id\": {msg.get('tool_call_id')!r}, "
                         f"but the model's call had the id {', '.join(map(str, offered))}. Copy "
                         "the id from the call: \"tool_call_id\": call[\"id\"].", see=RESULT)
                offered = [x for x in offered if x != msg.get("tool_call_id")]
        fail(head + "Each tool message must answer a call from the assistant message just before "
             "it, with \"tool_call_id\": call[\"id\"].", see=RESULT)
    if "tool_call_id" in message:
        fail(head + "A tool message needs \"tool_call_id\": call[\"id\"], so the model knows which "
             "call it answers.", see=RESULT)
    if "Invalid value: None" in message and any(m is None for m in messages):
        fail(head + "One of the messages you sent is None. Does run_tool return the tool message? "
             "return {\"role\": \"tool\", \"tool_call_id\": call[\"id\"], \"content\": "
             "json.dumps(result)}.", see=RESULT)
    if "Supported values are" in message:
        fail(head + "A message has a role the API doesn't know. A tool's result goes in a message "
             "with \"role\": \"tool\".", see=RESULT)
    if "Invalid tool at tools" in message:
        fail(head + "One of the tools you sent isn't a tool definition. Send the definitions: "
             "[EXAM_DATE_TOOL] in Task 1, then TOOLS.", see=SENDING)
    if "content" in message and "Missing required parameter" in message:
        fail(head + "An assistant message in your conversation has no content and no tool_calls. "
             "Append the model's message exactly as chat() gave it back: messages.append(message).",
             see=RESULT)
    if "could not parse the JSON body" in message:
        fail(head + "Something in your messages can't be sent as JSON. A tool message's content "
             "must be text: json.dumps(result).", see=RESULT)
    fail(head + "Read the API's message above: it says what's wrong with the conversation you sent.",
         see=THE_400)


def explain_crash(module, run):
    """Fail with the best explanation of an error the learner's code raised by accident."""
    exc = run.error
    message = str(exc)
    head = f"{run.what} crashed with {type(exc).__name__}: {message[:600]}\n"

    if isinstance(exc, Runaway):
        fail(f"{run.what} sent more than {REQUEST_LIMIT} requests to the model and was still "
             "going, so the check stopped it. Each request should carry the conversation so far: "
             "append the model's message (with its tool_calls) and one tool message per call "
             "before you call chat() again. And the loop must stop after max_steps model calls.",
             see=LOOP)
    if is_planner_error(module, exc):
        status, said = api_said(exc)
        if status == 400:
            explain_400(run, said)
        if status is not None:
            fail(head + "The model API said no. Read its message above.", see=READING)
    if isinstance(exc, getattr(module, "ToolError", ())):
        fail(head + "A tool raised ToolError, and it went up through your code. That's a problem "
             "the model can fix, so tell it: in run_tool, catch ToolError and answer the call with "
             "an error result, {\"error\": str(err)}, as JSON text (Task 5).", see=RAISES)
    if type(exc).__name__ == "ValidationError":
        fail(head + "The model's arguments failed your Pydantic model, which is right, but the "
             "error went up through your code. In run_tool, catch ValidationError and answer the "
             "call with an error result (Task 5).", see=BAD_ARGS)
    if isinstance(exc, json.JSONDecodeError):
        fail(head + "The model's arguments weren't valid JSON: models get it wrong sometimes. Don't "
             "let it crash: read them with ARGS[name].model_validate_json(...), which raises "
             "ValidationError for broken JSON too, and answer with an error result (Task 5).",
             see=BAD_ARGS)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key == "tool_calls":
            fail(head + "The model answered with text, so its message has no tool_calls. Check "
                 "first: if not message.get(\"tool_calls\"): return message[\"content\"].",
                 see=RUNNING)
        if key in ("function", "arguments", "name", "id"):
            fail(head + "A tool call looks like {\"id\": ..., \"type\": \"function\", \"function\": "
                 "{\"name\": ..., \"arguments\": ...}}: the name is call[\"function\"][\"name\"], the "
                 "arguments call[\"function\"][\"arguments\"], and the id call[\"id\"].", see=RUNNING)
        if key == "get_weather":
            fail(head + "The model asked for a tool that doesn't exist, get_weather. Models do "
                 "that. Check the name first, and answer with an error result: "
                 "if name not in FUNCTIONS: raise ToolError(...) inside run_tool's try (Task 5).",
                 see=RAISES)
        if key == "content":
            fail(head + "Read the model's text from its message: message[\"content\"].", see=RUNNING)
    if isinstance(exc, TypeError):
        if "argument after ** must be a mapping, not str" in message:
            fail(head + "call[\"function\"][\"arguments\"] is JSON TEXT, not a dictionary. Turn it "
                 "into one first: args = json.loads(call[\"function\"][\"arguments\"]), then "
                 "get_exam_date(**args).", see=RUNNING)
        if "object is not callable" in message and "'str'" in message:
            fail(head + "FUNCTIONS holds a name in quotes where the function should be. Its values "
                 "are the functions themselves, with no quotes and no brackets: "
                 "{\"get_exam_date\": get_exam_date, \"add_session\": add_session}.", see=RUNNING)
        if "list indices must be integers" in message:
            fail(head + "message[\"tool_calls\"] is a LIST of calls. Take one, "
                 "message[\"tool_calls\"][0], or loop over them.", see=RUNNING)
        if "string indices must be integers" in message:
            fail(head + "That's text, not a dictionary. A call's arguments are JSON text: "
                 "json.loads(...) them first. And the model's reply is response.json(), which "
                 "chat() already does for you.", see=RUNNING)
        if "can only concatenate str" in message or "unsupported operand" in message:
            fail(head + "add_session got hours that aren't a number (the model sent \"lots\"). "
                 "Check the arguments BEFORE you run the tool: "
                 "ARGS[name].model_validate_json(...) (Task 5).", see=BAD_ARGS)
        if "is not JSON serializable" in message:
            fail(head + "Something you put in a message can't be sent as JSON. If it's a Pydantic "
                 "model, pass its fields on: FUNCTIONS[name](**args.model_dump()).", see=BAD_ARGS)
        if "unexpected keyword argument" in message and "read_only" in message:
            fail(head + "Add read_only=False at the end of ask's def line (Task 7).", see=TASK7)
        if "unexpected keyword argument" in message and ("max_steps" in message
                                                         or "max_failures" in message):
            fail(head + "Keep ask's def line as the starter has it: "
                 "def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES):",
                 see=FUNCTIONS_SECTION)
        if "unexpected keyword argument" in message:
            fail(head + "The model's arguments don't match the Python function. Check the tool's "
                 "properties are named exactly like the function's parameters.", see=SCHEMA)
        if "NoneType" in message:
            fail(head + "Something is still None. Did you fill in EXAM_DATE_TOOL (Task 1), and "
                 "ADD_SESSION_TOOL, TOOLS and FUNCTIONS (Task 2)? Does run_tool return the tool "
                 "message?", see=PROJECT)
    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        if m and m.group(1) == "dict":
            fail(head + f"Messages and calls are dictionaries: use square brackets, "
                 f"[\"{m.group(2)}\"], not a dot.", see=RUNNING)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in NAMES:
            task, see, what = NAMES[name]
            fail(head + f"There's no {name} in your file yet: {task} asks for {what}.", see=see)
        if name in ("json", "httpx", "BaseModel", "Field", "Literal", "ValidationError"):
            fail(head + f"Keep the import lines at the top of the file, as the starter has them: "
                 f"{name} comes from there.", see=PROJECT)
    if httpx is not None and isinstance(exc, httpx.HTTPError):
        fail(head + "Send every request through the client you were given, with chat(client, "
             "model, messages, tools).", see=SENDING)
    fail(head + "Try the same question yourself: start the fake model (uv run course fake-llm "
         "llm-tool-calling), then run `uv run python work/llm-tool-calling/planner.py \"...\"` and "
         "read the error from the bottom up.", see=READING)


def expect_answer(module, run, want, see):
    """ask() must have worked and given back the model's final text, `want`."""
    if run.error is not None:
        explain_crash(module, run)
    if not run.requests:
        fail(f"{run.what} didn't send anything to the model the checks gave it. Call "
             "chat(client, model, messages, tools) with the client you were given.", see=SENDING)
    got = run.value
    last = (run.bodies[-1].get("messages") or [{}])[-1] if run.bodies else {}
    if got is None and len(run.requests) > 1 and isinstance(last, dict) and last.get("role") == "user":
        fail(f"{run.what} gave back None. Its second request to the model ended with your question "
             "again, so the model asked for the tool again (and a tool call has no text). Before "
             "you call chat() the second time, append the model's message, then a tool message "
             "with the result.", see=RESULT)
    if got is None:
        if run.printed:
            fail(f"{run.what} printed {run.printed[:200]!r} and gave back None. It should RETURN "
                 "the model's answer: return message[\"content\"].", see=FUNCTIONS_SECTION)
        fail(f"{run.what} gave back None, which means no `return` line ran. When the model "
             "answers with text, return it: return message[\"content\"].", see=FUNCTIONS_SECTION)
    if isinstance(got, dict):
        fail(f"{run.what} gave back the whole message, {json.dumps(got)[:200]}. Give back only its "
             "text: return message[\"content\"].", see=RUNNING)
    if got != want:
        fail(f"{run.what} gave back {str(got)[:200]!r}, but the model's last answer was {want!r}. "
             "Keep going until the model answers with text, then return message[\"content\"].",
             see=see)


def expect_tools_sent(run, names, see, every=True):
    """Each request (or the first) carried exactly these tools."""
    for i, body in enumerate(run.bodies if every else run.bodies[:1]):
        sent = body.get("tools")
        if not sent:
            fail(f"{run.what}: request {i + 1} to the model had no tools, so the model couldn't "
                 f"ask for one. Send the definitions every time: chat(client, model, messages, "
                 f"{'TOOLS' if len(names) > 1 else '[EXAM_DATE_TOOL]'}).", see=SENDING)
        got = tool_names(sent)
        if sorted(map(str, got)) != sorted(names):
            fail(f"{run.what}: request {i + 1} offered the tools {got}, but it should offer "
                 f"{names}.", see=see)


def expect_offered(module, run, name, see):
    """ask() worked, and every request offered the tool called `name`."""
    if run.error is not None:
        explain_crash(module, run)
    for i, body in enumerate(run.bodies):
        if name not in tool_names(body.get("tools")):
            sent = tool_names(body.get("tools"))
            fail(f"{run.what}: request {i + 1} to the model offered "
                 f"{'no tools' if not sent else 'only ' + ', '.join(map(str, sent))}, so the model "
                 f"couldn't ask for {name}. Send the tool definitions with every request: "
                 "chat(client, model, messages, [EXAM_DATE_TOOL]) in Task 1, and TOOLS from Task 2.",
                 see=see)


def expect_tool_message(run, msg, call_id, see):
    """msg must be a well-formed tool message answering call_id. Returns its parsed content."""
    if not isinstance(msg, dict) or msg.get("role") != "tool":
        fail(f"{run.what}: after the model's tool call, your conversation has {str(msg)[:150]}, but "
             "the answer should be a tool message: {\"role\": \"tool\", \"tool_call_id\": "
             "call[\"id\"], \"content\": json.dumps(result)}.", see=RESULT)
    if msg.get("tool_call_id") != call_id:
        fail(f"{run.what}: the tool message has \"tool_call_id\": {msg.get('tool_call_id')!r}, but "
             f"the call it answers has the id {call_id!r}.", see=RESULT)
    content = msg.get("content")
    if not isinstance(content, str):
        fail(f"{run.what}: the tool message's content is a {type(content).__name__}, "
             f"{str(content)[:120]}. Content must be TEXT: real APIs refuse anything else. Turn the "
             "result into JSON text: \"content\": json.dumps(result).", see=RESULT)
    try:
        return json.loads(content)
    except ValueError:
        fail(f"{run.what}: the tool message's content is {content[:120]!r}, which isn't JSON. Send "
             "the result as JSON text, json.dumps(result), so the model can read every field.",
             see=RESULT)


def turn(run, call_ids, see):
    """The assistant message with these call ids in the last request, and the tool messages after
    it. Checks the assistant message was sent back as it came, and the answers are in order."""
    messages = run.last_messages
    for i, msg in enumerate(messages):
        if isinstance(msg, dict) and msg.get("role") == "assistant" and ids_of(calls_of(msg)) == call_ids:
            break
    else:
        fail(f"{run.what}: the conversation your code sent never had the model's message with its "
             f"tool calls ({', '.join(call_ids)}). Append it as it came: messages.append(message), "
             "then the tool messages.", see=RESULT)
    for call in calls_of(msg):
        fn = call.get("function") if isinstance(call, dict) else None
        if (not isinstance(fn, dict) or call.get("type") != "function"
                or "arguments" not in fn):
            fail(f"{run.what}: the assistant message you sent back has a changed tool call, "
                 f"{json.dumps(call)[:160]}. Send the model's message back exactly as chat() gave "
                 "it: messages.append(message).", see=RESULT)
    answers = messages[i + 1:i + 1 + len(call_ids)]
    got = [m.get("tool_call_id") if isinstance(m, dict) else None for m in answers]
    if sorted(map(str, got)) == sorted(call_ids) and got != call_ids:
        fail(f"{run.what}: the model asked for {', '.join(call_ids)}, in that order, and your tool "
             f"messages answer {', '.join(map(str, got))}. Answer the calls in the order the model "
             "made them: loop over message[\"tool_calls\"] as it is, and append each answer as "
             "you go.", see=SEVERAL)
    return [expect_tool_message(run, m, cid, see) for m, cid in zip(answers, call_ids)]


def expect_result(run, got, want, call_id, see):
    if got != want:
        fail(f"{run.what}: the answer to {call_id} says {json.dumps(got)[:200]}, but that call "
             f"should give {json.dumps(want)}. Run the tool the call names, with the call's own "
             "arguments, and send back what it returns: json.dumps(result).", see=see)


def expect_error_result(run, got, call_id, mentions, see):
    """The answer to call_id must be an error result, {"error": "..."}, that mentions `mentions`."""
    if not isinstance(got, dict) or not isinstance(got.get("error"), str):
        fail(f"{run.what}: the answer to {call_id} is {json.dumps(got)[:200]}, but that call failed. "
             "Answer it with an error result, as JSON text: json.dumps({\"error\": \"...\"}).",
             see=see)
    if mentions.lower() not in got["error"].lower():
        fail(f"{run.what}: the error result for {call_id} says {got['error'][:200]!r}. Say what was "
             f"wrong, so the model can fix it: it should mention {mentions!r}.", see=see)


def expect_requests(run, n, why, see):
    if len(run.requests) != n:
        fail(f"{run.what} sent {len(run.requests)} request(s) to the model, but it should send "
             f"{n}: {why}", see=see)


def expect_gave_up(module, run, n, why, see):
    """ask() must raise PlannerError after exactly n model requests."""
    if run.error is None:
        fail(f"{run.what} gave back {str(run.value)[:150]!r}, but it should give up and raise "
             f"PlannerError: {why}", see=see)
    if not is_planner_error(module, run.error) or api_said(run.error)[0] is not None:
        explain_crash(module, run)
    expect_requests(run, n, why, see)


def plan_of(module):
    return [dict(s) if isinstance(s, dict) else s for s in getattr(module, "PLAN", [])]


def call_run_tool(module, call):
    """run_tool(call) directly. Returns (value, error)."""
    run_tool = get_function(module, "run_tool")
    what = f"run_tool({json.dumps(call)})"
    value, error, _ = call_learner(what, run_tool, call)
    return what, value, error
