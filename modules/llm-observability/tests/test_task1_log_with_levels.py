"""Log with levels"""

import contextlib
import logging
import re

from _checks import (KEY, LEVELS, PASTA, PRIVACY, TASK1, UNDO, expect, fake, fail, get_function, logs,
                     observe, run, script, settings_and_index)
from opentelemetry.trace import NoOpTracer

from course.testing import expect_env_not_tracked

SECONDS = re.compile(r"\d+(\.\d+)?\s*(s|ms|sec|seconds?)\b")


def asked(level, question=UNDO, fake_script=None, *, errors_ok=False):
    """Your ask() once, at this LOG_LEVEL, with every log record caught. With errors_ok, an error
    ask() raises is given back instead of failing the check."""
    module = observe()
    get_function(module, "ask")
    with fake(fake_script):
        with logs(module, level) as catch:
            settings, client, index = settings_and_index(module)
            with contextlib.closing(client):  # build_index() may have used it already
                if not errors_ok:
                    result = run(module, "ask", client, index, settings, question, NoOpTracer(),
                                 task="Task 1", see=TASK1)
                else:
                    try:
                        result = module.ask(client, index, settings, question, NoOpTracer())
                    except NotImplementedError:
                        fail("ask() isn't written yet: Task 1 asks you to write it.", see=TASK1)
                    except Exception as err:  # noqa: BLE001 - checked by the caller
                        result = err
    return module, result, catch


def test_no_env_file_is_committed():
    """no .env file is committed"""
    expect_env_not_tracked(see="lesson.md#your-env-file")


def test_setup_logging_reads_log_level():
    """setup_logging() sets the level LOG_LEVEL names, and INFO without it"""
    import os

    module = observe()
    root = logging.getLogger()
    saved = os.environ.get("LOG_LEVEL")
    try:
        for name, want in (("DEBUG", logging.DEBUG), ("warning", logging.WARNING),
                           ("INFO", logging.INFO), (None, logging.INFO)):
            if name is None:
                os.environ.pop("LOG_LEVEL", None)
            else:
                os.environ["LOG_LEVEL"] = name
            # As in a test run or a web server: logging is already set up, at another level.
            root.addHandler(logging.NullHandler())
            root.setLevel(logging.CRITICAL)
            run(module, "setup_logging", task="Task 1", see=TASK1)
            got = logging.getLevelName(root.level)
            if root.level == logging.CRITICAL:
                fail("When logging was already set up (as it is in tests and web servers), "
                     "setup_logging() changed nothing: logging.basicConfig() does nothing then, "
                     "unless you pass force=True, as in the lesson.", see=LEVELS)
            shown = f"LOG_LEVEL={name}" if name else "no LOG_LEVEL at all"
            expect(root.level == want,
                   f"With {shown}, setup_logging() should set the level "
                   f"{logging.getLevelName(want)}, but the root logger is at {got}. Read "
                   "`os.environ.get(\"LOG_LEVEL\") or \"INFO\"`, and pass it upper-cased as "
                   "basicConfig's level=.", see=LEVELS)
    finally:
        if saved is None:
            os.environ.pop("LOG_LEVEL", None)
        else:
            os.environ["LOG_LEVEL"] = saved


def test_info_logs_each_question_with_its_time():
    """at INFO, ask() logs the question and how long it took, and nothing at DEBUG"""
    module, result, catch = asked("INFO")
    if isinstance(result, Exception):
        raise result
    infos = [r for r in catch.records if r.levelno == logging.INFO and UNDO in r.getMessage()]
    expect(infos,
           f"At LOG_LEVEL=INFO, ask() logged nothing at INFO with the question in it. After the "
           "answer, log it: log.info(\"Asked %r in %.2f s\", question, seconds). Records I saw: "
           f"{catch.lines()[:6]}", see=LEVELS)
    expect(any(SECONDS.search(r.getMessage()) for r in infos),
           f"Your INFO line {infos[0].getMessage()!r} has no time in it. Time ask() with "
           "time.perf_counter() before and after, and log the difference in seconds, like "
           "\"in 0.42 s\".", see=LEVELS)
    expect(all(r.name != "root" for r in infos),
           "Your INFO line went through the root logger (logging.info(...)). Give each file its "
           "own logger: `log = logging.getLogger(__name__)` at the top (observe.py has one), then "
           "log.info(...).", see=LEVELS)
    debugs = [r for r in catch.records if r.levelno == logging.DEBUG]
    expect(not debugs,
           f"At LOG_LEVEL=INFO, DEBUG lines still came out: {[r.getMessage() for r in debugs][:3]}. "
           "Log them with log.debug(), and let the level hide them.", see=LEVELS)


def test_debug_logs_the_retrieved_chunk_ids():
    """at DEBUG, ask() logs the retrieved chunk ids"""
    module, result, catch = asked("DEBUG")
    if isinstance(result, Exception):
        raise result
    ids = [chunk["id"] for chunk in result["chunks"]]
    debugs = [r.getMessage() for r in catch.records if r.levelno == logging.DEBUG]
    expect(any(all(i in m for i in ids) for m in debugs),
           f"At LOG_LEVEL=DEBUG, I expected a DEBUG line with the retrieved chunk ids, {ids}, but "
           f"the DEBUG lines were: {debugs[:4]}. After retrieve(), log.debug(\"Retrieved %s\", "
           "\", \".join(chunk[\"id\"] for chunk in chunks)).", see=LEVELS)


def test_warning_says_i_dont_know():
    """at WARNING, an "I don't know" is logged, and INFO lines are hidden"""
    module, result, catch = asked("WARNING", PASTA)
    if isinstance(result, Exception):
        raise result
    a = module.assistant
    expect(result.get("answer") == a.NO_ANSWER,
           f"ask(\"{PASTA}\") should give back NO_ANSWER without asking the model (its best chunk "
           f"scores under settings[\"min_score\"]), but its answer was {result.get('answer')!r}.",
           see=TASK1)
    warnings = [r.getMessage() for r in catch.records if r.levelno == logging.WARNING]
    expect(any("know" in m.lower() for m in warnings),
           f"For \"{PASTA}\", ask() should log a WARNING that says \"I don't know\" (and why: the "
           f"best score). The WARNING lines were: {warnings}.", see=LEVELS)
    infos = [r for r in catch.records if r.levelno == logging.INFO]
    expect(not infos,
           f"At LOG_LEVEL=WARNING, INFO lines still came out: {[r.getMessage() for r in infos][:3]}.",
           see=LEVELS)


def test_error_logs_the_status_and_still_raises():
    """a failed model call is logged at ERROR with its status, and still raises"""
    module, result, catch = asked("INFO", UNDO, script(chat_error=503), errors_ok=True)
    a = module.assistant
    expect(isinstance(result, a.AssistantError) or "AssistantError" in repr(result),
           f"When the model API answers 503, ask() should log the error and raise it again (`raise` "
           f"on its own, in the except block), so the caller knows. It gave back {short(result)}.",
           see=LEVELS)
    errors = [r.getMessage() for r in catch.records if r.levelno == logging.ERROR]
    expect(any("503" in m for m in errors),
           f"When the model API answers 503, ask() should log at ERROR with the status, 503. The "
           f"ERROR lines were: {errors}. In `except assistant.AssistantError as err:`, "
           "log.error(..., err.status), then `raise`.", see=LEVELS)


def short(value):
    text = repr(value)
    return text if len(text) < 80 else text[:77] + "..."


def test_no_key_and_no_prompt_in_the_logs():
    """the logs never hold the key, and no INFO line holds the prompt"""
    module, result, catch = asked("DEBUG")
    if isinstance(result, Exception):
        raise result
    a = module.assistant
    every = [r.getMessage() for r in catch.records]
    expect(not any(KEY in m for m in every),
           "A log line holds the API key. Never log the key, or the settings dictionary or "
           "headers that carry it: anyone who can read the logs could use it.", see=PRIVACY)
    loud = [r.getMessage() for r in catch.records if r.levelno >= logging.INFO]
    chunk = result["chunks"][0]["text"][:60]
    expect(not any(a.SYSTEM[:50] in m or chunk in m for m in loud),
           "An INFO (or louder) line holds the whole prompt: the system prompt or a chunk's text. "
           "Prompts are long, and with real users can hold personal data: log the question and "
           "the chunk ids, never the prompt.", see=PRIVACY)


def test_the_assistant_logs_through_its_own_logger():
    """assistant.py logs "Indexed ..." through a logger of its own, at INFO"""
    module = observe()
    with fake():
        with logs(module, "INFO") as catch:
            settings_and_index(module)
        indexed = [r for r in catch.records if "Indexed" in r.getMessage()]
        expect(indexed,
               "No log record says \"Indexed 256 chunks: ...\". In your assistant.py, give the file "
               "its own logger, `log = logging.getLogger(__name__)`, and turn build_index()'s "
               "print(..., file=sys.stderr) into log.info(...).", see=TASK1)
        expect(indexed[0].name == "assistant",
               f"\"Indexed ...\" was logged through the logger {indexed[0].name!r}, not assistant.py's "
               "own. Add `log = logging.getLogger(__name__)` near the top of assistant.py, and use "
               "log.info(...), not logging.info(...).", see=LEVELS)
        expect(indexed[0].levelno == logging.INFO,
               f"\"Indexed ...\" was logged at {indexed[0].levelname}: use log.info(...).", see=LEVELS)
        with logs(module, "WARNING") as quiet:
            settings_and_index(module)
        expect(not [r for r in quiet.records if "Indexed" in r.getMessage()],
               "At LOG_LEVEL=WARNING, \"Indexed ...\" still came out.", see=LEVELS)


def test_logging_is_configured_in_one_place():
    """logging is configured once, in observe.py, never in assistant.py"""
    from course.testing import work_dir

    text = (work_dir() / "assistant.py").read_text()
    expect("basicConfig" not in text,
           "assistant.py calls logging.basicConfig(). Configure logging once, in the program that "
           "runs (observe.py's setup_logging()); a file that others import only gets a logger "
           "with logging.getLogger(__name__).", see=LEVELS)
