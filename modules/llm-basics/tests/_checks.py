"""Shared helpers for this module's task checks (not a test file itself).

Nothing here calls a model. The checks compare the learner's functions with the course's own
numbers: token counts from course.tokenizer, the example price table, and responses the checks
make up themselves (so a learner's edited recorded_calls.json can't change what is graded).
Floats are compared with a tolerance, never with ==.
"""

from __future__ import annotations

import contextlib
import io
import math
import random
import re
from pathlib import Path

from course.testing import FriendlyFailure, fail, load_solution, slug

# Lesson anchors
MODEL = "lesson.md#what-a-language-model-does"
TOKENS = "lesson.md#tokens"
OWN_TOKENIZER = "lesson.md#every-model-has-its-own-tokenizer"
WINDOW = "lesson.md#the-context-window"
NO_MEMORY = "lesson.md#the-model-remembers-nothing-between-calls"
CUTOFF = "lesson.md#knowledge-cut-off-dates"
COST = "lesson.md#what-a-call-costs"
SOFTMAX = "lesson.md#from-scores-to-probabilities-softmax"
TEMPERATURE = "lesson.md#temperature"
TOP_P = "lesson.md#top-p"
SEED = "lesson.md#picking-a-token-with-a-seed"
REASONING = "lesson.md#reasoning-models"
EFFORT = "lesson.md#effort-instead-of-temperature"
USAGE = "lesson.md#reading-usage"
TOO_LOW = "lesson.md#why-the-estimate-is-too-low"
TRIM = "lesson.md#fitting-a-long-chat-into-the-window"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-count-tokens"
TASK2 = "lesson.md#task-2-cost-of-one-call"
TASK3 = "lesson.md#task-3-cost-of-a-conversation"
TASK4 = "lesson.md#task-4-see-how-temperature-and-top-p-change-the-output"
TASK5 = "lesson.md#task-5-read-the-real-cost-from-a-reasoning-models-usage"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
KEY_SAFE = "lesson.md#keep-your-key-out-of-git"
TASK7 ="lesson.md#task-7-trim-history-to-fit-a-context-limit"

# The course's numbers. The checks keep their own copies: a learner who edits the ones in
# solution.py is told to put them back, not graded against their own edit.
PRICES = {
    "example-mini": {"input": 0.15, "output": 0.60},
    "example-large": {"input": 2.50, "output": 10.00},
    "example-reasoner": {"input": 1.10, "output": 4.40},
}
SCORES = {"mango": 2.0, "apple": 1.5, "banana": 1.0, "kiwi": 0.0, "durian": -1.5}
CHAT = [
    {"role": "system", "content": "You are a patient Python tutor. Keep answers short."},
    {"role": "user", "content": "What is a list in Python?"},
    {"role": "assistant", "content": "A list holds several values in order, like [1, 2, 3]. You can add to it and change it."},
    {"role": "user", "content": "How do I add an item to one?"},
    {"role": "assistant", "content": "Use append: numbers.append(4) puts 4 at the end of the list called numbers."},
    {"role": "user", "content": "And how do I remove the last item?"},
    {"role": "assistant", "content": "Use pop: numbers.pop() removes the last item and gives it back to you."},
]

FUNCTION_TASKS = {
    "count": ("Task 1", TASK1), "call_cost": ("Task 2", TASK2),
    "count_messages": ("Task 3", TASK3), "turn_tokens": ("Task 3", TASK3),
    "conversation_cost": ("Task 3", TASK3), "softmax": ("Task 4", TASK4),
    "keep_top_p": ("Task 4", TASK4), "sample": ("Task 4", TASK4),
    "try_settings": ("Task 4", TASK4), "read_usage": ("Task 5", TASK5),
    "actual_cost": ("Task 5", TASK5), "reasoning_tokens": ("Task 5", TASK5),
    "estimated_cost": ("Task 5", TASK5), "compare": ("Task 6", TASK6), "trim_history": ("Task 7", TASK7),
}


# ---------------------------------------------------------------------------------------------
# The course's own answers


def tokens(text: str) -> int:
    from course.tokenizer import count_tokens
    return count_tokens(text)


def ref_cost(model, input_tokens, output_tokens):
    price = PRICES[model]
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000


def ref_count_messages(messages):
    return sum(tokens(m["content"]) for m in messages)


def ref_turns(messages):
    return [(ref_count_messages(messages[:i]), tokens(m["content"]))
            for i, m in enumerate(messages) if m["role"] == "assistant"]


def ref_softmax(scores, temperature):
    if temperature == 0:
        best = max(scores, key=scores.get)
        return {t: 1.0 if t == best else 0.0 for t in scores}
    weights = {t: math.exp(s / temperature) for t, s in scores.items()}
    total = sum(weights.values())
    return {t: w / total for t, w in weights.items()}


def ref_top_p(probs, top_p):
    kept, total = {}, 0
    for token, p in sorted(probs.items(), key=lambda pair: pair[1], reverse=True):
        kept[token] = p
        total += p
        if total >= top_p:
            break
    return {t: p / total for t, p in kept.items()}


def close(a, b) -> bool:
    """Two costs or probabilities are the same, give or take float rounding."""
    return isinstance(a, (int, float)) and not isinstance(a, bool) and \
        math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


def money(x) -> str:
    return f"{x:.10f}".rstrip("0").rstrip(".") if isinstance(x, float) else repr(x)


def shown(d: dict) -> str:
    """A dictionary of probabilities, rounded to 3 places, for messages."""
    if not isinstance(d, dict):
        return repr(d)
    return "{" + ", ".join(f"{k!r}: {round(v, 3) if isinstance(v, float) else v!r}"
                           for k, v in d.items()) + "}"


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load solution.py fresh, explaining the crashes that are about this module's setup."""
    try:
        return load_solution("solution.py")
    except FriendlyFailure as failure:
        text = failure.friendly
        if "No module named 'course'" in text or "No module named 'pydantic'" in text \
                or "No module named 'tokenizers'" in text or "tokenizers package isn't installed" in text \
                or "No module named 'httpx'" in text or "No module named 'dotenv'" in text:
            fail("Your file crashed while loading: a package it imports isn't installed in the "
                 "Python that ran it. In the terminal, in the course folder, run `uv sync`, "
                 "then check again with `uv run course check llm-basics`.", see=TRY)
        if "name 'BaseModel' is not defined" in text:
            fail("Your file crashed while loading: BaseModel isn't defined. Keep the line "
                 "`from pydantic import BaseModel` at the top of the file.", see=USAGE)
        m = re.search(r"name '(CompletionTokensDetails)' is not defined", text)
        if m:
            fail("Your file crashed while loading: Usage uses CompletionTokensDetails before it "
                 "exists. Write class CompletionTokensDetails ABOVE class Usage.", see=TASK5)
        raise


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    return Path(path).read_text() if path else ""


def function(module, name):
    func = getattr(module, name, None)
    task, see = FUNCTION_TASKS[name]
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS)
        fail(f"I can't find a function called {name} in your file ({task}). Keep the "
             f"`def {name}(...)` line from the starter file, spelled exactly like that.",
             see=see)
    if not callable(func):
        fail(f"{name} should be a function, but in your file it's {func!r}.", see=see)
    return func


class Outcome:
    """What happened when a learner function ran: its value, any error, anything printed."""

    def __init__(self, call: str, value=None, error: BaseException | None = None, printed=""):
        self.call, self.value, self.error, self.printed = call, value, error, printed


def unwritten(err: BaseException, func) -> str:
    """The name of the function whose `raise NotImplementedError` ran: the innermost frame, so a
    stub that main() or try_settings() calls is named, not main() itself."""
    tb = err.__traceback__
    while tb is not None and tb.tb_next is not None:
        tb = tb.tb_next
    return tb.tb_frame.f_code.co_name if tb is not None else getattr(func, "__name__", "function")


def not_a_value_error(o: Outcome, see: str) -> None:
    """The learner raised an error on purpose, but a plain Exception (or similar) where the task
    asks for a ValueError."""
    if type(o.error) in (Exception, RuntimeError):
        fail(f"{o.call} raised {type(o.error).__name__}({str(o.error)!r}). Raise a ValueError "
             "instead: raise ValueError(...). Code that calls yours can then catch that one "
             "kind of error.", see=see)


def run(func, *args, **kwargs) -> Outcome:
    shown_args = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    out = io.StringIO()
    call = f"{getattr(func, '__name__', 'function')}({shown_args})"
    try:
        with contextlib.redirect_stdout(out):
            value = func(*args, **kwargs)
    except NotImplementedError as err:
        fail(f"{unwritten(err, func)}() isn't written yet. Replace its "
             "`raise NotImplementedError` line with your code.", see=PROJECT)
    except Exception as err:  # noqa: BLE001 - the learner's crash, explained by the caller
        return Outcome(call, error=err, printed=out.getvalue())
    return Outcome(call, value=value, printed=out.getvalue())


def short(value) -> str:
    if value == CHAT:
        return "CHAT"
    if value == SCORES:
        return "SCORES"
    if isinstance(value, random.Random):
        return "rng"
    if isinstance(value, float):
        return money(value)
    if isinstance(value, dict) and "usage" in value and "choices" in value:
        usage = value["usage"]
        details = usage.get("completion_tokens_details", "missing")
        if isinstance(details, dict):
            details = f"reasoning_tokens {details.get('reasoning_tokens')}"
        elif details is None:
            details = "completion_tokens_details null"
        else:
            details = "no completion_tokens_details"
        return (f"<a response from {value.get('model')!r}: prompt_tokens {usage.get('prompt_tokens')}, "
                f"completion_tokens {usage.get('completion_tokens')}, {details}>")
    if isinstance(value, dict) and "request" in value and "response" in value:
        request = value["request"]
        return (f"<a record: {len(request.get('messages', []))} message(s) sent to "
                f"{request.get('model')!r}>")
    if isinstance(value, dict) and value and all(isinstance(v, float) for v in value.values()):
        text = shown(value)
        return text if len(text) <= 100 else text[:97] + "..."
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def crashed(o: Outcome, see: str) -> None:
    """The learner's function raised: say so, in plain words."""
    err = o.error
    fail(f"{o.call} crashed with {type(err).__name__}: {err}\nTry the same call yourself at the "
         f"prompt: uv run python -i work/{slug()}/solution.py", see=see)


def printed_not_returned(o: Outcome, see: str) -> None:
    if o.value is None and o.printed.strip():
        fail(f"{o.call} printed {o.printed.strip()!r} and gave back None. Use `return`, not "
             "print(): the checks (and the next tasks) use what the function gives back.",
             see=FUNCTIONS)
    if o.value is None:
        fail(f"{o.call} gave back None: no `return` line ran. End the function with a "
             "`return ...`.", see=see)


# ---------------------------------------------------------------------------------------------
# Task 1


def check_count(module, text):
    count = function(module, "count")
    o = run(count, text)
    expected = tokens(text)
    if o.error is not None:
        crashed(o, TASK1)
    printed_not_returned(o, TASK1)
    got = o.value
    if isinstance(got, (list, tuple)):
        fail(f"{o.call} gave back a list, {short(got)}, not a number. Give back HOW MANY "
             "tokens: return count_tokens(text).", see=TOKENS)
    if hasattr(got, "ids"):
        fail(f"{o.call} gave back the tokenizer's Encoding, not a number. Give back how many "
             "tokens: return count_tokens(text), or len(tok.encode(text).ids).", see=TOKENS)
    if isinstance(got, bool) or not isinstance(got, int):
        fail(f"{o.call} gave back {short(got)}, but it should give back a whole number "
             f"({expected}).", see=TOKENS)
    if got == expected:
        return
    if got == len(text):
        fail(f"{o.call} gave back {got}: that's the number of characters, len(text). The "
             f"tokenizer cuts {text!r} into {expected} tokens. Use return count_tokens(text).",
             see=TOKENS)
    if got == len(text.split()):
        fail(f"{o.call} gave back {got}: that's the number of words. Tokens aren't words: "
             f"{text!r} is {expected} tokens. Use return count_tokens(text).", see=TOKENS)
    if got in (len(text) // 4, round(len(text) / 4), math.ceil(len(text) / 4)):
        fail(f"{o.call} gave back {got}: that's the 4-characters-a-token rule of thumb. It's for "
             f"guessing in your head; the tokenizer says {expected}. Use "
             "return count_tokens(text).", see=TOKENS)
    fail(f"{o.call} gave back {got}, but the course's tokenizer counts {expected} tokens. Use "
         "return count_tokens(text).", see=TOKENS)


# ---------------------------------------------------------------------------------------------
# Task 2


def check_prices_unchanged(module):
    theirs = getattr(module, "PRICES", None)
    if theirs != PRICES:
        fail("PRICES in your file isn't the table the starter gave you any more. Put it back as it "
             f"was:\nPRICES = {PRICES!r}\nThe checks use the course's example prices.", see=COST)


def check_call_cost(module, model, input_tokens, output_tokens):
    call_cost = function(module, "call_cost")
    check_prices_unchanged(module)
    o = run(call_cost, model, input_tokens, output_tokens)
    expected = ref_cost(model, input_tokens, output_tokens)
    price = PRICES[model]
    if o.error is not None:
        crashed(o, TASK2)
    printed_not_returned(o, TASK2)
    got = o.value
    if isinstance(got, str):
        fail(f"{o.call} gave back the text {got!r}. Give back the number itself (the checks and "
             "later tasks add costs up): return the cost, not a message about it.", see=COST)
    if not isinstance(got, (int, float)) or isinstance(got, bool):
        fail(f"{o.call} gave back {short(got)}, but it should give back a cost in dollars, a "
             f"number: {money(expected)}.", see=COST)
    if close(got, expected):
        return
    tokens_in, tokens_out = input_tokens, output_tokens
    if close(got, expected * 1_000_000):
        fail(f"{o.call} gave back {money(got)}, a million times too much. The prices are dollars "
             "per MILLION tokens: divide by 1_000_000.", see=COST)
    if close(got, expected * 1000):
        fail(f"{o.call} gave back {money(got)}, a thousand times too much. The prices are per "
             "MILLION tokens, not per thousand: divide by 1_000_000.", see=COST)
    if close(got, (tokens_in * price["output"] + tokens_out * price["input"]) / 1_000_000):
        fail(f"{o.call} gave back {money(got)}: the input and output prices are swapped. Input "
             "tokens go with price[\"input\"], output tokens with price[\"output\"].", see=COST)
    if close(got, (tokens_in + tokens_out) * price["input"] / 1_000_000) or \
            close(got, (tokens_in + tokens_out) * price["output"] / 1_000_000):
        fail(f"{o.call} gave back {money(got)}: it used one price for all the tokens. Input and "
             "output have different prices: input tokens times price[\"input\"], plus output "
             "tokens times price[\"output\"].", see=COST)
    for places in range(0, 9):
        if got == round(expected, places) and expected != round(expected, places):
            fail(f"{o.call} gave back {money(got)}, rounded. The full cost is "
                 f"{money(expected)}. Don't round in call_cost: later tasks add costs up, and "
                 "rounding first makes the total wrong. Round only when you show a number.",
                 see=COST)
    fail(f"{o.call} gave back {money(got)}, but it should be {money(expected)}: "
         f"({tokens_in} × {price['input']} + {tokens_out} × {price['output']}) / 1,000,000.",
         see=COST)


def check_unknown_model(module):
    call_cost = function(module, "call_cost")
    o = run(call_cost, "gpt-9", 10, 10)
    if o.error is None:
        fail(f"{o.call} gave back {short(o.value)}, but there's no price for 'gpt-9'. Raise an "
             "error instead: if model not in PRICES: raise ValueError(f\"no price for model "
             "{model!r}\")", see=TASK2)
    if isinstance(o.error, KeyError):
        fail(f"{o.call} crashed with KeyError: {o.error}. That's Python's error, and it doesn't "
             "say what's wrong. Check first: if model not in PRICES: raise "
             "ValueError(f\"no price for model {model!r}\")", see=TASK2)
    if not isinstance(o.error, ValueError):
        not_a_value_error(o, TASK2)
        crashed(o, TASK2)
    if "gpt-9" not in str(o.error):
        fail(f"{o.call} raised ValueError({str(o.error)!r}). Name the model in the message, so "
             "whoever reads it knows which one: ValueError(f\"no price for model {model!r}\")",
             see=TASK2)


# ---------------------------------------------------------------------------------------------
# Task 3


def check_count_messages(module, messages):
    func = function(module, "count_messages")
    o = run(func, messages)
    expected = ref_count_messages(messages)
    if o.error is not None:
        if isinstance(o.error, TypeError) and "string indices" in str(o.error):
            fail(f"{o.call} crashed with TypeError: {o.error}. Each message is a dictionary: "
                 "loop `for message in messages:` and count message[\"content\"].", see=TASK3)
        crashed(o, TASK3)
    printed_not_returned(o, TASK3)
    got = o.value
    if got == expected:
        return
    if got == sum(tokens(str(m)) for m in messages):
        fail(f"{o.call} gave back {got}: it counted each whole dictionary, {{'role': ..., "
             "'content': ...}, keys and quotes included. Count only the text: "
             "count(message[\"content\"]).", see=TASK3)
    if messages and got == tokens(messages[-1]["content"]):
        fail(f"{o.call} gave back {got}: only the last message. Add up the tokens of EVERY "
             "message's content.", see=TASK3)
    if got == len(messages):
        fail(f"{o.call} gave back {got}: the number of messages. Add up the TOKENS in each "
             "message's content instead: total += count(message[\"content\"]).", see=TASK3)
    fail(f"{o.call} gave back {short(got)}, but the messages' contents add up to {expected} "
         "tokens.", see=TASK3)


def check_turn_tokens(module, messages):
    func = function(module, "turn_tokens")
    o = run(func, messages)
    expected = ref_turns(messages)
    if o.error is not None:
        crashed(o, TASK3)
    printed_not_returned(o, TASK3)
    got = o.value
    if not isinstance(got, list):
        fail(f"{o.call} gave back {short(got)}, but it should give back a list of pairs, one "
             f"per assistant message: {expected}.", see=TASK3)
    pairs = [tuple(p) if isinstance(p, (list, tuple)) else p for p in got]
    if pairs == expected:
        return
    if len(pairs) != len(expected):
        fail(f"{o.call} gave back {len(pairs)} pairs, but the chat has {len(expected)} assistant "
             f"messages: one call each. Expected {expected}. Add a pair only when "
             "message[\"role\"] == \"assistant\".", see=TASK3)
    if not all(isinstance(p, tuple) and len(p) == 2 for p in pairs):
        fail(f"{o.call} gave back {short(got)}. Each item should be a pair, "
             "(input tokens, output tokens): turns.append((input_tokens, output_tokens)).",
             see=TASK3)
    outputs_ok = [p[1] for p in pairs] == [e[1] for e in expected]
    ins = [p[0] for p in pairs]
    assistant_at = [i for i, m in enumerate(messages) if m["role"] == "assistant"]
    if outputs_ok:
        newest_only = [tokens(messages[i - 1]["content"]) for i in assistant_at]
        with_reply = [ref_count_messages(messages[:i + 1]) for i in assistant_at]
        no_replies = [ref_count_messages([m for m in messages[:i] if m["role"] != "assistant"])
                      for i in assistant_at]
        no_system = [ref_count_messages([m for m in messages[:i] if m["role"] != "system"])
                     for i in assistant_at]
        if ins == newest_only:
            fail(f"{o.call} gave back {pairs}: the input is only the newest question each time. "
                 "But the model remembers nothing, so every call sends the WHOLE history: "
                 f"count_messages(messages[:i]). Expected {expected}.", see=NO_MEMORY)
        if ins == with_reply:
            fail(f"{o.call} gave back {pairs}: the input includes the reply itself. The reply is "
                 "what comes back, not what's sent: count_messages(messages[:i]) stops just "
                 f"before it. Expected {expected}.", see=TASK3)
        if ins == no_replies:
            fail(f"{o.call} gave back {pairs}: the input leaves out the model's earlier replies. "
                 "Your program sends those back too, every turn: count all of messages[:i]. "
                 f"Expected {expected}.", see=NO_MEMORY)
        if ins == no_system:
            fail(f"{o.call} gave back {pairs}: the input leaves out the system prompt. It's sent "
                 f"with every call: count all of messages[:i]. Expected {expected}.",
                 see=NO_MEMORY)
        fail(f"{o.call} gave back {pairs}, but the inputs should be {[e[0] for e in expected]}: "
             "every message before each reply, count_messages(messages[:i]).", see=TASK3)
    fail(f"{o.call} gave back {pairs}, but it should be {expected}: for each assistant message, "
         "(tokens of everything before it, tokens of the reply).", see=TASK3)


def check_conversation_cost(module, model, messages):
    func = function(module, "conversation_cost")
    o = run(func, model, messages)
    expected = sum(ref_cost(model, i, out) for i, out in ref_turns(messages))
    if o.error is not None:
        crashed(o, TASK3)
    printed_not_returned(o, TASK3)
    got = o.value
    if close(got, expected):
        return
    total_once = ref_cost(model, ref_count_messages(messages[:-1]), tokens(messages[-1]["content"]))
    if close(got, total_once):
        fail(f"{o.call} gave back {money(got)}: the cost of the LAST call only. Add up the cost "
             f"of every call: {money(expected)}. Loop over turn_tokens(messages).", see=TASK3)
    if isinstance(got, (int, float)) and got != 0 and close(got, round(expected, 6)):
        fail(f"{o.call} gave back {money(got)}, rounded. Give back the full total, "
             f"{money(expected)}.", see=COST)
    fail(f"{o.call} gave back {short(got)}, but it should be {money(expected)}: "
         "call_cost(model, input_tokens, output_tokens) for each pair from "
         "turn_tokens(messages), added up.", see=TASK3)


# ---------------------------------------------------------------------------------------------
# Task 4


def probs_match(got, expected, missing_is_zero=False) -> bool:
    if not isinstance(got, dict) or set(got) - set(expected):
        return False
    for token, p in expected.items():
        if token not in got:
            if missing_is_zero and p == 0:
                continue
            return False
        if not close(got[token], p) and not math.isclose(got[token], p, abs_tol=1e-9):
            return False
    return True


def check_softmax(module, scores, temperature):
    func = function(module, "softmax")
    o = run(func, dict(scores), temperature)
    expected = ref_softmax(scores, temperature)
    if o.error is not None:
        if isinstance(o.error, ZeroDivisionError) and temperature == 0:
            fail(f"{o.call} crashed with ZeroDivisionError: you can't divide by a temperature of "
                 "0. Handle it first: if temperature == 0, give back 1.0 for the top-scoring "
                 "token and 0.0 for the others.", see=TEMPERATURE)
        if isinstance(o.error, OverflowError):
            fail(f"{o.call} crashed with OverflowError: math.exp got a huge number. Divide each "
                 "score by the temperature (score / temperature), don't multiply.",
                 see=TEMPERATURE)
        crashed(o, TASK4)
    printed_not_returned(o, TASK4)
    got = o.value
    if isinstance(got, list):
        fail(f"{o.call} gave back a list. Give back a dictionary, {{token: probability}}, with "
             "the same tokens as the scores.", see=SOFTMAX)
    if not isinstance(got, dict):
        fail(f"{o.call} gave back {short(got)}, but it should give back a dictionary of "
             f"probabilities: {shown(expected)}.", see=SOFTMAX)
    if probs_match(got, expected, missing_is_zero=temperature == 0):
        return
    if set(got) != set(scores) and not (temperature == 0 and set(got) <= set(scores)):
        fail(f"{o.call} gave back the tokens {sorted(got)}, but it should have one probability "
             f"for each token in the scores: {sorted(scores)}.", see=SOFTMAX)
    values = [v for v in got.values() if isinstance(v, (int, float))]
    if temperature == 0:
        fail(f"{o.call} gave back {shown(got)}. Temperature 0 means \"always the top token\": "
             f"1.0 for the top-scoring one, 0.0 for the others: {shown(expected)}.",
             see=TEMPERATURE)
    if values and all(round(v, 3) == v for v in values) and probs_match(
            got, {t: round(p, 3) for t, p in expected.items()}):
        fail(f"{o.call} gave back rounded probabilities. Give back the full numbers; round only "
             "when you show them.", see=SOFTMAX)
    if len(values) == len(got) and not math.isclose(sum(values), 1.0, abs_tol=1e-6):
        fail(f"{o.call} gave back probabilities that add up to {round(sum(values), 3)}, not 1. "
             "After math.exp, divide each weight by the total of all the weights.", see=SOFTMAX)
    if temperature != 1 and probs_match(got, ref_softmax(scores, 1)):
        fail(f"{o.call} gave back the same probabilities as temperature 1: the temperature "
             "changed nothing. Divide each score by the temperature INSIDE math.exp: "
             "math.exp(score / temperature).", see=TEMPERATURE)
    if temperature not in (0, 1) and probs_match(got, ref_softmax(scores, 1 / temperature)):
        fail(f"{o.call} gave back {shown(got)}: it multiplied by the temperature. Divide "
             "instead: math.exp(score / temperature). A higher temperature should make the "
             "probabilities MORE even.", see=TEMPERATURE)
    fail(f"{o.call} gave back {shown(got)}, but it should be {shown(expected)} (rounded here). "
         "For each token, math.exp(score / temperature); then divide each by their total.",
         see=SOFTMAX)


def check_keep_top_p(module, probs, top_p):
    func = function(module, "keep_top_p")
    given = dict(probs)
    o = run(func, given, top_p)
    expected = ref_top_p(probs, top_p)
    if o.error is not None:
        if isinstance(o.error, ZeroDivisionError):
            fail(f"{o.call} crashed with ZeroDivisionError: it kept no tokens at all. Add the "
                 "token to kept and to the total FIRST, then check if total >= top_p: the "
                 "token that reaches top_p is kept.", see=TOP_P)
        crashed(o, TASK4)
    printed_not_returned(o, TASK4)
    got = o.value
    if given != probs:
        fail(f"{o.call} changed the dictionary it was given (it now holds {shown(given)}). "
             "Build a new dictionary and give that back: {token: p / total for token, p in "
             "kept.items()}.", see=TASK4)
    if not isinstance(got, dict):
        fail(f"{o.call} gave back {short(got)}, but it should give back a dictionary: "
             f"{shown(expected)}.", see=TOP_P)
    if probs_match(got, expected):
        if list(got) != list(expected):
            fail(f"{o.call} gave back the right tokens, but in the order {list(got)}. Give them "
                 f"back highest first, {list(expected)}: that's the order the sorted loop "
                 "adds them in.", see=TASK4)
        return
    ordered = sorted(probs.items(), key=lambda pair: pair[1], reverse=True)
    if set(got) == set(expected):
        fail(f"{o.call} kept the right tokens, but gave back {shown(got)}. Scale them so they "
             "add up to 1 again: divide each kept probability by the total of the kept ones. "
             f"Expected {shown(expected)}.", see=TOP_P)
    if len(got) == len(expected) + 1 and set(got) > set(expected):
        fail(f"{o.call} kept {list(got)}, one token too many: {list(expected)} already add up "
             "to top_p. Stop as soon as the total reaches it: if total >= top_p: break (>=, "
             "not >).", see=TOP_P)
    if len(got) == len(expected) - 1 and set(got) < set(expected):
        fail(f"{o.call} kept {sorted(got)}, but the token that takes the total to top_p is kept "
             f"too: {list(expected)}. Add the token first, then check if total >= top_p.",
             see=TOP_P)
    in_given_order = []
    total = 0
    for token, p in probs.items():
        in_given_order.append(token)
        total += p
        if total >= top_p:
            break
    if [t for t, _ in ordered] != list(probs) and set(got) == set(in_given_order):
        fail(f"{o.call} kept {sorted(got)}: the first tokens in the dictionary, not the most "
             "likely. Sort from most to least likely first: "
             "sorted(probs.items(), key=lambda pair: pair[1], reverse=True).", see=TOP_P)
    fail(f"{o.call} gave back {shown(got)}, but it should be {shown(expected)} (rounded here): "
         "the most likely tokens, until they add up to at least top_p, scaled to add up to 1.",
         see=TOP_P)


def draws(func, probs, seed, n):
    """n tokens from the learner's sample(), with one rng made from seed; a crash on any draw
    becomes a plain message."""
    rng = random.Random(seed)
    picked = []
    for _ in range(n):
        o = run(func, dict(probs), rng)
        if o.error is not None:
            fail(f"sample({shown(probs)}, rng) crashed with {type(o.error).__name__}: {o.error}, "
                 f"after {len(picked)} good draws with rng = random.Random({seed}). Try it "
                 f"yourself at the prompt: uv run python -i work/{slug()}/solution.py", see=SEED)
        picked.append(o.value)
    return picked


def check_sample_basics(module):
    func = function(module, "sample")
    probs = {"yes": 0.6, "no": 0.3, "maybe": 0.1}
    o = run(func, dict(probs), random.Random(1))
    if o.error is not None:
        if isinstance(o.error, TypeError) and "Random" in str(o.error):
            fail(f"{o.call} crashed with TypeError: {o.error}. rng is already a random number "
                 "generator: call its method, rng.choices(...), don't call rng itself.", see=SEED)
        crashed(o, TASK4)
    printed_not_returned(o, TASK4)
    got = o.value
    if isinstance(got, list):
        fail(f"{o.call} gave back a list, {got!r}. rng.choices(...) always gives back a list: "
             "take the token out of it with [0].", see=SEED)
    if isinstance(got, tuple) and len(got) == 2:
        fail(f"{o.call} gave back {got!r}, a (token, probability) pair. Give back just the "
             "token: rng.choices(list(probs), weights=list(probs.values()))[0].", see=SEED)
    if got not in probs:
        fail(f"{o.call} gave back {short(got)}, but it should give back one of the tokens: "
             f"{list(probs)}.", see=SEED)


def check_sample_repeats(module):
    func = function(module, "sample")
    probs = {"yes": 0.6, "no": 0.3, "maybe": 0.1}
    random.seed(1)
    first = draws(func, probs, 7, 30)
    random.seed(2)
    second = draws(func, probs, 7, 30)
    other_seed = draws(func, probs, 8, 30)
    if first != second:
        fail("sample() picked different tokens from two rngs made with the same seed. Use the "
             "rng you're given: rng.choices(...), not random.choices(...). That's what makes a "
             "seed repeat.", see=SEED)
    if first == other_seed and len(set(first)) == 1:
        fail(f"sample() picked {first[0]!r} every time. Pick at random, each token as likely as "
             "its probability: rng.choices(list(probs), weights=list(probs.values()))[0].",
             see=SEED)


def check_sample_odds(module):
    func = function(module, "sample")
    probs = {"yes": 0.6, "no": 0.3, "maybe": 0.1}
    n = 3000
    picked = draws(func, probs, 2026, n)
    counts = {t: picked.count(t) for t in probs}
    if len(set(picked)) == 1:
        fail(f"sample() picked {picked[0]!r} all {n} times. Pick at random, each token as likely "
             "as its probability: rng.choices(list(probs), weights=list(probs.values()))[0].",
             see=SEED)
    if all(abs(counts[t] / n - 1 / 3) < 0.04 for t in probs):
        fail(f"sample() picked each token about equally often ({counts} out of {n}), but "
             f"\"yes\" has probability 0.6. Pass the probabilities as weights: "
             "rng.choices(list(probs), weights=list(probs.values()))[0].", see=SEED)
    for token, p in probs.items():
        if abs(counts[token] / n - p) > 0.04:
            fail(f"sample() picked {counts} out of {n}, but with probabilities {probs} it should "
                 f"pick \"yes\" about {int(0.6 * n)} times. The weights must be in the same order "
                 "as the tokens: list(probs) and list(probs.values()).", see=SEED)
    never = draws(func, {"yes": 1.0, "no": 0.0}, 3, 200)
    if "no" in never:
        fail("sample() picked a token whose probability is 0. Pass the probabilities as "
             "weights: rng.choices(list(probs), weights=list(probs.values()))[0].", see=SEED)


def check_try_settings(module):
    """The starter's try_settings, run on the learner's three functions."""
    func = function(module, "try_settings")
    o = run(func, dict(SCORES), 1, 0.5, n=400, seed=5)
    if o.error is not None:
        crashed(o, TASK4)
    got = o.value
    if not isinstance(got, dict) or set(got) - {"mango", "apple"} or sum(got.values()) != 400:
        fail(f"try_settings(SCORES, 1, 0.5, n=400) gave back {short(got)}, but with top_p 0.5 "
             "only mango and apple can come up, 400 times in all. Is try_settings still as the "
             "starter wrote it?", see=TASK4)
    o = run(func, dict(SCORES), 0, 1.0, n=50, seed=5)
    if o.error is not None:
        crashed(o, TASK4)
    if o.value != {"mango": 50}:
        fail(f"try_settings(SCORES, 0, 1.0, n=50) gave back {short(o.value)}, but temperature 0 "
             "should pick mango every time: {'mango': 50}.", see=TEMPERATURE)


# ---------------------------------------------------------------------------------------------
# Task 5


def response(model="example-reasoner", prompt=50, completion=900, reasoning=800, reply="42",
             details=True, total=True):
    """A chat response. details: True (with reasoning_tokens, which may be None for null),
    "empty" (no reasoning_tokens in it), None (null) or False (left out). total=False leaves
    total_tokens out."""
    usage = {"prompt_tokens": prompt, "completion_tokens": completion,
             "prompt_tokens_details": {"cached_tokens": 0}}
    if total:
        usage["total_tokens"] = prompt + completion
    if details is True:
        usage["completion_tokens_details"] = {"reasoning_tokens": reasoning,
                                              "accepted_prediction_tokens": 0}
    elif details == "empty":
        usage["completion_tokens_details"] = {"accepted_prediction_tokens": 0}
    elif details is None:
        usage["completion_tokens_details"] = None
    return {"id": "chatcmpl-check", "object": "chat.completion", "created": 1796895000,
            "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": reply,
                                                 "refusal": None}, "finish_reason": "stop"}],
            "usage": usage}


def models(module):
    from pydantic import BaseModel
    found = {}
    for name in ("CompletionTokensDetails", "Usage"):
        cls = getattr(module, name, None)
        if cls is None:
            if re.search(rf"^[ \t]+class {name}\b", source_of(module), re.MULTILINE):
                fail(f"Your file has `class {name}` but it's indented. Move it to the very left "
                     "edge of the line.", see=TASK5)
            fail(f"I can't find a class called {name} in your file. Task 5 asks you to write it, "
                 "under the `# Task 5` comment. Check the spelling, capital letters included.",
                 see=TASK5)
        if not (isinstance(cls, type) and issubclass(cls, BaseModel)):
            fail(f"{name} should be a Pydantic model: class {name}(BaseModel):", see=USAGE)
        found[name] = cls
    return found["CompletionTokensDetails"], found["Usage"]


def usage_crash(o: Outcome, usage: dict) -> None:
    """Explain the crashes that come from reading usage with the Usage model."""
    name = type(o.error).__name__
    errors = o.error.errors() if name == "ValidationError" and hasattr(o.error, "errors") else []
    fields = {err["loc"][-1] for err in errors if err.get("loc")}
    if "reasoning_tokens" in fields:
        sent = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", "nothing")
        fail(f"{o.call} crashed with a ValidationError about reasoning_tokens, for a usage that "
             f"sends {'null' if sent is None else sent} for it. Real providers send null, or "
             "leave it out, when they don't report it. Write it "
             "reasoning_tokens: int | None = None, and count None as 0.", see=USAGE)
    if "completion_tokens_details" in fields:
        has = "it as null" if "completion_tokens_details" in usage else "none"
        fail(f"{o.call} crashed with a ValidationError about completion_tokens_details, for a "
             f"usage that has {has}. It's optional: some models and providers leave it out, or "
             "send null. Write it completion_tokens_details: CompletionTokensDetails | None = None",
             see=USAGE)
    if "total_tokens" in fields:
        fail(f"{o.call} crashed with a ValidationError about total_tokens, for a usage that "
             "leaves it out. Some providers do, and you don't need it to price a call. Write it "
             "total_tokens: int | None = None.", see=USAGE)
    if name == "ValidationError":
        fail(f"{o.call} crashed with a ValidationError:\n{o.error}\nUsage's fields are "
             "prompt_tokens: int, completion_tokens: int, total_tokens: int | None = None and "
             "completion_tokens_details: CompletionTokensDetails | None = None.", see=USAGE)
    if isinstance(o.error, TypeError) and "positional argument" in str(o.error):
        fail(f"{o.call} crashed with TypeError: {o.error}. Make a model from a dictionary "
             "with Usage.model_validate(response[\"usage\"]).", see=USAGE)


def check_read_usage(module, resp):
    details_cls, usage_cls = models(module)
    func = function(module, "read_usage")
    o = run(func, resp)
    usage = resp["usage"]
    if o.error is not None:
        usage_crash(o, usage)
        crashed(o, TASK5)
    printed_not_returned(o, TASK5)
    got = o.value
    if isinstance(got, dict):
        fail(f"{o.call} gave back a dictionary. Give back a Usage: "
             "Usage.model_validate(response[\"usage\"]).", see=USAGE)
    if not isinstance(got, usage_cls):
        fail(f"{o.call} gave back {short(got)}, but it should give back a Usage: "
             "Usage.model_validate(response[\"usage\"]).", see=USAGE)
    for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
        if field in usage and getattr(got, field, None) != usage[field]:
            fail(f"{o.call} gave back a Usage whose {field} is {getattr(got, field, None)!r}, but "
                 f"the response says {usage[field]}. Give Usage a field `{field}: int`.",
                 see=USAGE)
    return got


def check_reasoning_tokens(module, resp, expected):
    models(module)
    func = function(module, "reasoning_tokens")
    o = run(func, resp)
    if o.error is not None:
        usage_crash(o, resp["usage"])
        if isinstance(o.error, AttributeError) and "NoneType" in str(o.error):
            fail(f"{o.call} crashed with AttributeError: {o.error}. This usage has no "
                 "completion_tokens_details, so it's None. Check first: if "
                 "usage.completion_tokens_details is None: return 0.", see=USAGE)
        if isinstance(o.error, (KeyError, TypeError)):
            fail(f"{o.call} crashed with {type(o.error).__name__}: {o.error}. Read it through "
                 "your Usage model, which copes with a missing or null "
                 "completion_tokens_details: usage = read_usage(response).", see=USAGE)
        crashed(o, TASK5)
    if o.value is None and not o.printed.strip():
        fail(f"{o.call} gave back None, but it should be {expected}: this usage doesn't report "
             "its reasoning tokens (reasoning_tokens is null or left out), and the function "
             "counts that as 0: if details is None or details.reasoning_tokens is None: "
             "return 0.", see=USAGE)
    printed_not_returned(o, TASK5)
    if o.value != expected:
        fail(f"{o.call} gave back {short(o.value)}, but it should be {expected}: "
             "usage.completion_tokens_details.reasoning_tokens, or 0 when "
             "completion_tokens_details (or reasoning_tokens in it) is None.", see=USAGE)


def check_actual_cost(module, resp):
    models(module)
    func = function(module, "actual_cost")
    o = run(func, resp)
    usage = resp["usage"]
    model = resp["model"]
    expected = ref_cost(model, usage["prompt_tokens"], usage["completion_tokens"])
    if o.error is not None:
        usage_crash(o, resp["usage"])
        crashed(o, TASK5)
    printed_not_returned(o, TASK5)
    got = o.value
    if close(got, expected):
        return
    reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
    prompt, completion = usage["prompt_tokens"], usage["completion_tokens"]
    if reasoning and close(got, ref_cost(model, prompt, completion + reasoning)):
        fail(f"{o.call} gave back {money(got)}: it counted the reasoning tokens twice. "
             f"completion_tokens ({completion}) already INCLUDES the {reasoning} reasoning "
             f"tokens. The cost is call_cost(model, prompt_tokens, completion_tokens) = "
             f"{money(expected)}.", see=USAGE)
    if reasoning and close(got, ref_cost(model, prompt, completion - reasoning)):
        fail(f"{o.call} gave back {money(got)}: it left the reasoning tokens out. You can't see "
             "them, but they're billed as output tokens. The cost is call_cost(model, "
             f"prompt_tokens, completion_tokens) = {money(expected)}.", see=REASONING)
    if close(got, ref_cost(model, 0, prompt + completion)) or \
            close(got, ref_cost(model, prompt + completion, 0)):
        fail(f"{o.call} gave back {money(got)}: it priced total_tokens at one price. Input and "
             "output have different prices: call_cost(response[\"model\"], "
             f"usage.prompt_tokens, usage.completion_tokens) = {money(expected)}.", see=USAGE)
    for other in PRICES:
        if other != model and close(got, ref_cost(other, prompt, completion)):
            fail(f"{o.call} gave back {money(got)}: {other}'s prices, but this response is "
                 f"from {model}. Use the response's own model: response[\"model\"].", see=TASK5)
    fail(f"{o.call} gave back {short(got)}, but it should be {money(expected)}: "
         "call_cost(response[\"model\"], usage.prompt_tokens, usage.completion_tokens).",
         see=TASK5)


def record(messages, reply, model="example-reasoner", prompt=999, completion=5000,
           reasoning=4900):
    return {"request": {"model": model, "reasoning_effort": "high", "messages": messages},
            "response": response(model, prompt, completion, reasoning, reply)}


def check_estimated_cost(module, rec):
    func = function(module, "estimated_cost")
    o = run(func, rec)
    request, resp = rec["request"], rec["response"]
    model = request["model"]
    reply = resp["choices"][0]["message"]["content"]
    expected = ref_cost(model, ref_count_messages(request["messages"]), tokens(reply))
    if o.error is not None:
        usage_crash(o, resp["usage"])
        crashed(o, TASK5)
    printed_not_returned(o, TASK5)
    got = o.value
    if close(got, expected):
        return
    usage = resp["usage"]
    if close(got, ref_cost(model, usage["prompt_tokens"], usage["completion_tokens"])):
        fail(f"{o.call} gave back {money(got)}: the REAL cost, from usage. The estimate is what "
             "you could work out before the call, from the text alone: count_messages of the "
             f"request's messages, and count of the reply. Expected {money(expected)}.",
             see=TOO_LOW)
    if close(got, ref_cost(model, tokens(request["messages"][-1]["content"]), tokens(reply))):
        fail(f"{o.call} gave back {money(got)}: it counted only the last message of the request. "
             "Every message in it was sent: count_messages(request[\"messages\"]). Expected "
             f"{money(expected)}.", see=TASK5)
    if close(got, ref_cost(model, tokens(reply), ref_count_messages(request["messages"]))):
        fail(f"{o.call} gave back {money(got)}: input and output are swapped. The request's "
             "messages are the input; the reply is the output.", see=TASK5)
    fail(f"{o.call} gave back {short(got)}, but it should be {money(expected)}: "
         "call_cost(request[\"model\"], count_messages(request[\"messages\"]), count(reply)).",
         see=TASK5)


# ---------------------------------------------------------------------------------------------
# Task 6


def ref_trim(messages, limit):
    system, rest = [], list(messages)
    if rest and rest[0]["role"] == "system":
        system = [rest.pop(0)]
    while len(rest) > 1 and ref_count_messages(system + rest) > limit:
        rest.pop(0)
    if ref_count_messages(system + rest) > limit:
        return None
    return system + rest


def roles(messages):
    return [m.get("role") if isinstance(m, dict) else m for m in messages]


def check_trim(module, messages, limit):
    func = function(module, "trim_history")
    given = [dict(m) for m in messages]
    o = run(func, given, limit)
    expected = ref_trim(messages, limit)
    if given != messages:
        fail(f"{o.call} changed the list it was given: it now has {len(given)} messages, not "
             f"{len(messages)}. Copy it first, rest = list(messages), and drop messages from the "
             "copy.", see=TASK7)
    if expected is None:
        if o.error is None:
            fail(f"{o.call} gave back {short(o.value)}, but even the system prompt and the "
                 f"newest message are more than {limit} tokens. Raise a ValueError that says "
                 "so: nothing you could send fits.", see=TASK7)
        if not isinstance(o.error, ValueError):
            not_a_value_error(o, TASK7)
            crashed(o, TASK7)
        return
    if o.error is not None:
        crashed(o, TASK7)
    printed_not_returned(o, TASK7)
    got = o.value
    if not isinstance(got, list):
        fail(f"{o.call} gave back {short(got)}, but it should give back a list of messages.",
             see=TASK7)
    if got == expected:
        return
    fits = isinstance(got, list) and all(isinstance(m, dict) and "content" in m for m in got) \
        and ref_count_messages(got) <= limit
    has_system = messages[0]["role"] == "system"
    if has_system and (not got or got[0] != messages[0]):
        fail(f"{o.call} dropped the system prompt. Keep it, always: it holds your "
             "instructions. Take it out first, system = [rest.pop(0)], and put it back at the "
             "front at the end.", see=TRIM)
    if not got or got[-1] != messages[-1]:
        fail(f"{o.call} dropped the newest message, {messages[-1]['content']!r}. Drop the "
             "OLDEST messages (rest.pop(0)), never the newest: it's what the conversation is about right now.",
             see=TRIM)
    if not fits:
        fail(f"{o.call} gave back messages that add up to {ref_count_messages(got)} tokens, more "
             f"than the limit of {limit}. Keep dropping the oldest while "
             "count_messages(system + rest) > limit.", see=TASK7)
    if ref_count_messages(messages) == limit or ref_count_messages(expected) == limit:
        fail(f"{o.call} dropped a message it didn't need to: {ref_count_messages(expected)} "
             f"tokens fit a limit of {limit} exactly. Drop only while the count is MORE than "
             "the limit: count_messages(system + rest) > limit.", see=TASK7)
    fail(f"{o.call} gave back {len(got)} messages ({roles(got)}), but only the oldest should be "
         f"dropped, and only until it fits: {len(expected)} messages, {roles(expected)}.",
         see=TASK7)


# ---------------------------------------------------------------------------------------------
# Task 6: run it on a real model. The code is graded on the course's fake model; the real run is
# graded only through the live_run.json that `uv run course live llm-basics` writes.

TEST_KEY = "course-test-key"
QUESTION_FOR_CHECKS = [{"role": "user", "content": "Is 1,001 a prime number?"}]


def check_compare(module, messages, resp):
    func = function(module, "compare")
    o = run(func, messages, resp)
    reply = resp["choices"][0]["message"]["content"] or ""
    usage = resp["usage"]
    details = usage.get("completion_tokens_details") or {}
    expected = {"estimated_input": ref_count_messages(messages), "real_input": usage["prompt_tokens"],
                "estimated_output": tokens(reply), "real_output": usage["completion_tokens"],
                "reasoning_tokens": details.get("reasoning_tokens") or 0}
    if o.error is not None:
        usage_crash(o, usage)
        if isinstance(o.error, TypeError) and resp["choices"][0]["message"]["content"] is None:
            fail(f"{o.call} crashed with TypeError: {o.error}. This reply's content is None (a "
                 "model may send no text, for example only a refusal). Count an empty text "
                 "instead: reply = response[\"choices\"][0][\"message\"][\"content\"] or \"\".",
                 see=TASK6)
        if isinstance(o.error, (KeyError, TypeError)):
            fail(f"{o.call} crashed with {type(o.error).__name__}: {o.error}, on a usage of "
                 f"{short(usage)}. Real providers leave parts of usage out, or send null. Read it "
                 "only through your Task 5 functions, which cope: usage = read_usage(response), "
                 "and reasoning_tokens(response).", see=TASK6)
        crashed(o, TASK6)
    printed_not_returned(o, TASK6)
    got = o.value
    if not isinstance(got, dict):
        fail(f"{o.call} gave back {short(got)}, but it should give back a dictionary: {expected}.",
             see=TASK6)
    if set(got) != set(expected):
        fail(f"{o.call} gave back the keys {sorted(got)}, but it should have exactly "
             f"{list(expected)}.", see=TASK6)
    how = {"estimated_input": "count_messages(messages)",
           "real_input": "usage.prompt_tokens",
           "estimated_output": "count(reply), the reply's text",
           "real_output": "usage.completion_tokens (reasoning included)",
           "reasoning_tokens": "reasoning_tokens(response)"}
    for key, value in expected.items():
        if got[key] != value:
            fail(f"{o.call} gave {key} = {got[key]!r}, but it should be {value}: {how[key]}.",
                 see=TASK6)


@contextlib.contextmanager
def environment(**values):
    """Set environment variables for one check, and put them back afterwards."""
    import os
    old = {k: os.environ.get(k) for k in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def check_main(module):
    from course.testing import fake_llm
    main = getattr(module, "main", None)
    if not callable(main):
        fail("I can't find main() in your file. It came with the starter: copy it back from "
             "modules/llm-basics/starter/solution.py.", see=TASK6)
    with fake_llm(api_key=TEST_KEY) as llm:
        with environment(LLM_BASE_URL=llm.base_url, LLM_API_KEY=TEST_KEY, LLM_MODEL="course-reasoner"):
            o = run(main)
        sent = list(llm.model_requests)
    if o.error is not None:
        crashed(o, TASK6)
    if len(sent) != 1 or sent[0]["body"] is None or sent[0]["body"].get("model") != "course-reasoner":
        asked = [r["body"].get("model") if isinstance(r["body"], dict) else None for r in sent]
        fail("main(), with LLM_MODEL=course-reasoner set, should send one request for "
             f"course-reasoner to LLM_BASE_URL, but it sent {len(sent)} request(s), for "
             f"{asked}. main() came with the starter: is it as the starter wrote it?", see=TASK6)
    for line in ("real_output: 480", "reasoning_tokens: 448"):
        if line not in o.printed:
            fail(f"main() printed:\n{o.printed}\nbut not {line!r}, which the fake model's usage "
                 "says. Is main() as the starter wrote it?", see=TASK6)


def check_env_is_ignored():
    from course.testing import expect_env_not_tracked, expect_no_keys_committed, git_ok
    expect_env_not_tracked(see=KEY_SAFE)
    if not git_ok("check-ignore", "-q", ".env"):
        fail("Git doesn't ignore .env yet, so `git add -A` would commit your key. Add a line "
             ".env to the .gitignore file at the top of your repository (the course folder), "
             "and commit it.", see=KEY_SAFE)
    expect_no_keys_committed(see=KEY_SAFE)


def check_live_run():
    try:
        from course.testing import expect_live_run
    except ImportError:
        fail("Your copy of the course is older than this task. Run `uv run course upgrade`, then "
             "check again.", see=TASK6)
    record = expect_live_run("llm-basics", min_calls=1, see=TASK6)
    calls = [c for c in record.get("calls", []) if c.get("status") == 200]
    counted = [c for c in calls if isinstance(c.get("usage"), dict)
               and isinstance(c["usage"].get("prompt_tokens"), int)
               and isinstance(c["usage"].get("completion_tokens"), int)]
    if not counted:
        fail("work/llm-basics/live_run.json has a real call, but no usage numbers in it: the "
             "provider didn't send prompt_tokens and completion_tokens, so there's nothing to "
             "compare. Try another model (or provider), run `uv run course live llm-basics` "
             "again, and commit the new live_run.json.", see=TASK6)
    return record
