"""Stream the reply"""

import inspect
import json
import time

from _checks import (
    CHECK_KEY, ERROR, EXPLAINED, STREAMING, TASK7, check_openai_request, env_for, explain_crash,
    fake_llm, get_function, learner,
)

from course.testing import FriendlyFailure, expect, fail

OPTIONAL = True

MESSAGES = [{"role": "system", "content": "You explain Python errors to beginners."},
            {"role": "user", "content": ERROR}]
WHAT = "stream([system message, user message])"


def collect(module, llm):
    """Run the learner's stream(); give back each piece with the time it arrived, and the body."""
    stream = get_function(module, "stream")
    before = len(llm.model_requests)
    pieces, error = [], None
    try:
        result = stream(MESSAGES)
        if isinstance(result, (str, list)) or result is None:
            fail(f"{WHAT} gave back {str(result)[:120]!r} all at once. stream() should hand over "
                 "each piece as it arrives, with yield piece, instead of return.", see=STREAMING)
        for piece in result:
            pieces.append((time.monotonic(), piece))
    except NotImplementedError:
        fail("stream() isn't written yet. Replace its `raise NotImplementedError` line with your "
             "code (Task 7).", see=TASK7)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001
        error = exc
    body = check_openai_request(llm, WHAT, before, see=TASK7)
    if body is None:
        if error is not None:
            explain_crash(WHAT, error, TASK7)
        fail(f"{WHAT} didn't send anything to the model the checks started. Use "
             "base_url, key, model = settings(), as send() does.", see=TASK7)
    if body.get("stream") is not True:
        fail(f"{WHAT} didn't ask for a stream, so the model sent its reply in one piece. Add "
             "\"stream\": True to the body.", see=STREAMING)
    if error is not None:
        if isinstance(error, json.JSONDecodeError):
            fail(f"{WHAT} crashed with {type(error).__name__}: {error}\nNot every line of the "
                 "stream is JSON: there are blank lines between events, and the last event is "
                 "data: [DONE]. Skip lines that don't start with data:, and stop at [DONE] before "
                 "you call json.loads().", see=STREAMING)
        if isinstance(error, TypeError) and "NoneType" in str(error):
            fail(f"{WHAT} crashed with {type(error).__name__}: {error}\nThe last chunk's delta has "
                 "no content (it only says why the reply finished), so .get(\"content\") gives "
                 "None there. Yield a piece only if it holds text: if piece: yield piece.",
                 see=STREAMING)
        explain_crash(WHAT, error, STREAMING)
    return pieces, body


def test_stream_yields_the_reply_in_pieces():
    """stream() asks for a stream, and yields pieces of text that make up the whole reply"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm)) as module:
        if not inspect.isgeneratorfunction(get_function(module, "stream")):
            source = inspect.getsource(module.stream) if hasattr(module, "stream") else ""
            if "NotImplementedError" not in source:
                fail("stream() has no yield in it, so it can't hand over pieces as they arrive. "
                     "Write yield piece for each piece of text, instead of collecting them and "
                     "returning them.", see=STREAMING)
        pieces, body = collect(module, llm)
        texts = [p for _, p in pieces]
        if not texts:
            fail(f"{WHAT} yielded nothing. Each data: line holds a chunk; its text is in "
                 "chunk[\"choices\"][0][\"delta\"].get(\"content\").", see=STREAMING)
        bad = [p for p in texts if not isinstance(p, str)]
        if bad:
            if bad[0] is None:
                fail(f"{WHAT} yielded None: the last chunk's delta has no content, so "
                     ".get(\"content\") gives None. Yield a piece only if it holds text: "
                     "if piece: yield piece.", see=STREAMING)
            fail(f"{WHAT} yielded {repr(bad[0])[:160]}. Yield only the text in each chunk: "
                 "chunk[\"choices\"][0][\"delta\"].get(\"content\").", see=STREAMING)
        joined = "".join(texts)
        if joined != EXPLAINED:
            fail(f"{WHAT} yielded pieces that join to {joined[:160]!r}, but the reply was "
                 f"{EXPLAINED[:160]!r}. Yield each piece as it is: no spaces added or taken away.",
                 see=STREAMING)
        expect(len([t for t in texts if t]) > 3,
               f"{WHAT} yielded the reply in {len(texts)} piece(s). Yield each chunk's text as it "
               "arrives, not all of it at the end.", see=STREAMING)


def test_pieces_arrive_as_they_are_written():
    """the first piece arrives before the model has finished"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm)) as module:
        pieces, _ = collect(module, llm)
        if len(pieces) < 2:
            fail(f"{WHAT} yielded {len(pieces)} piece(s). Yield each chunk's text as it arrives.",
                 see=STREAMING)
        spread = pieces[-1][0] - pieces[0][0]
        expect(spread > 0.4,
               f"{WHAT} yielded every piece at once, at the end ({spread:.2f} s apart), so the user "
               "still waits for the whole reply. Read the answer as it comes: "
               "with httpx.stream(\"POST\", url, ...) as response:, then response.iter_lines(). "
               "httpx.post() waits for the whole answer before it gives it to you.",
               see=STREAMING)
