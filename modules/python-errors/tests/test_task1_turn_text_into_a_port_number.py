"""Turn text into a port number"""

from _checks import ONLY_EXPECTED, RAISING, TRY, expect_message, not_written, raises, returns, solution

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-1-turn-text-into-a-port-number"
CHECK_FIRST = "lesson.md#check-first-or-just-try"


def test_parse_port_turns_text_into_a_number():
    """parse_port() turns text into a number"""
    parse_port = get_function(solution(), "parse_port")
    for text, expected in [("8080", 8080), ("443", 443), (" 443 ", 443)]:
        crashes = [(ValueError, f"got '{text}'",
                    f"int() ignores spaces around a number, so int({text!r}) is {expected}, but "
                    "your own check said no. Checking first means guessing everything int() "
                    "accepts. Don't check: try int(text) and catch the ValueError if it fails.",
                    CHECK_FIRST)]
        got = returns(parse_port, text, crashes=crashes)
        what = f"parse_port({text!r}) gave back {got!r}"
        expect(got is not None,
               f"{what}: no `return` line ran. Inside the try, write return int(text).",
               see="lesson.md#functions")
        expect(not isinstance(got, str),
               f"{what}, which is still text. Give back the number: return int(text).", see=STEPS)
        expect(got == expected, f"parse_port({text!r}) should give back {expected}, but it gave "
               f"back {got!r}.", see=STEPS)


def test_parse_port_explains_text_that_is_not_a_number():
    """parse_port() raises ValueError with a clear message for text that isn't a number"""
    parse_port = get_function(solution(), "parse_port")
    for text in ["abc", "80a", ""]:
        what = f"parse_port({text!r})"
        expected = f"port must be a number, got '{text}'"
        exc = raises(parse_port, text, should="raise ValueError", see=RAISING)
        message = str(exc)
        if isinstance(exc, ValueError) and "invalid literal for int()" in message:
            fail(f"{what} raised Python's own error: ValueError: {message}\nThat message is "
                 "written for programmers. Catch it with try / except ValueError: and raise your "
                 f"own, clearer one: raise ValueError(f\"port must be a number, got '{{text}}'\")",
                 see=TRY)
        expect(isinstance(exc, ValueError),
               f"{what} raised {type(exc).__name__}: {message}\nIt should raise ValueError: the "
               "error Python uses for a value of the right type (text) with the wrong content. "
               "Write raise ValueError(...).", see=RAISING)
        expect_message(what, exc, [], f"ValueError(\"{expected}\")", see=RAISING)
        expect(message != f"port must be a number, got {text}",
               f"{what} raised ValueError: {message}\nAlmost: put quotes around the text, so a "
               f"reader can see exactly what it was (even when it's empty): {expected}",
               see=STEPS)
        expect(message == expected,
               f"{what} raised ValueError: {message}\nThe message should be exactly: {expected}",
               see=STEPS)


def test_parse_port_lets_other_errors_crash():
    """parse_port() catches only ValueError: other errors still crash"""
    parse_port = get_function(solution(), "parse_port")
    intro = ("parse_port(None) should crash with Python's own TypeError. None isn't text with "
             "a typo in it: passing None is a bug in the code that called parse_port(), and the "
             "programmer needs to see Python's real error to find it.")
    try:
        got = parse_port(None)
    except NotImplementedError as exc:
        not_written("parse_port", exc)
    except ValueError as exc:
        fail(f"{intro} Yours raised ValueError: {exc}\nSo your except catches more than "
             "ValueError. Name only the error you expect: except ValueError: (not except:, "
             "except Exception:, or except (ValueError, TypeError):).", see=ONLY_EXPECTED)
    except Exception:  # noqa: BLE001 - Python's own error got through, as it should
        return
    else:
        fail(f"{intro} Yours gave back {got!r} instead, so your except catches every kind of "
             "error and hides it. Name only the error you expect: except ValueError:",
             see=ONLY_EXPECTED)
