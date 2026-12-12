"""One client for any OpenAI-compatible provider"""

from _checks import (
    CHECK_KEY, DEAD_URL, ERROR, ERRORS, KEYS, PROVIDERS, TASK4, WRONG_KEY, attempt,
    check_openai_request, env_for, error_class, expect_timeout, explain_crash, fake_llm,
    get_function, httpx, learner, model_requests, read_timeouts,
)

from course.testing import expect, fail

MESSAGES = [{"role": "user", "content": ERROR}]
DOTENV_DEAD_URL = "http://127.0.0.1:9/from-dotenv/v1"  # nothing listens there either
STILL_BASE_URL = ("send(...) still sent its request to BASE_URL, the address written in your file. "
                  "From now on the address comes only from .env: use base_url, key, model = "
                  "settings() in send().")


def still_uses_base_url(error):
    """Whether send() crashed trying to reach the starter's BASE_URL (DEAD_URL in the checks)."""
    if httpx is None or not isinstance(error, httpx.ConnectError):
        return False
    request = getattr(error, "_request", None)
    return request is not None and str(request.url).startswith(DEAD_URL + "/")


def test_settings_come_from_env():
    """settings() gives back the base URL, the key and the model, all from .env"""
    with fake_llm() as llm, learner(env_for(llm, LLM_MODEL="course-small")) as module:
        settings = get_function(module, "settings")
        value, error, printed = attempt("settings()", settings)
        if error is not None:
            explain_crash("settings()", error, TASK4)
        want = (llm.base_url, CHECK_KEY, "course-small")
        if isinstance(value, list):
            value = tuple(value)
        if not isinstance(value, tuple) or len(value) != 3:
            fail(f"settings() gave back {value!r}. It should give back three things, in this order: "
                 "return base_url, key, model.", see=TASK4)
        if value[0] == DEAD_URL or value[2] == "course-model":
            fail(f"settings() gave back {value!r}: that's BASE_URL or MODEL from the starter, not "
                 "the values in .env. Read all three from the environment: "
                 "os.environ[\"LLM_BASE_URL\"], os.environ[\"LLM_API_KEY\"], "
                 "os.environ[\"LLM_MODEL\"].", see=PROVIDERS)
        if sorted(value) == sorted(want) and value != want:
            fail(f"settings() gave back {value!r}: the right values, in the wrong order. Give back "
                 "the base URL, then the key, then the model.", see=TASK4)
        expect(value == want or (value[0].rstrip("/"), *value[1:]) == want,
               f"settings() gave back {value!r}, but .env holds LLM_BASE_URL={want[0]}, "
               f"LLM_API_KEY={want[1]} and LLM_MODEL={want[2]}.", see=TASK4)


def test_send_takes_everything_from_env():
    """send() uses only .env: another model, and a base URL that ends in / (like Gemini's)"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(
            env_for(llm, LLM_BASE_URL=llm.base_url + "/", LLM_MODEL="course-small")) as module:
        send = get_function(module, "send")
        what = "send(...) with LLM_BASE_URL ending in / and LLM_MODEL=course-small"
        before = len(llm.model_requests)
        with read_timeouts() as timeouts:
            value, error, printed = attempt(what, send, MESSAGES)
        doubled = [r for r in llm.requests if "//" in r["path"]]
        if doubled:
            fail(f"{what} sent its request to {doubled[-1]['path']}, with two slashes: the base URL "
                 "ends in / already, and your code adds another. Gemini's documented base URL ends "
                 "in /, so take it off once, in settings(): "
                 "os.environ[\"LLM_BASE_URL\"].rstrip(\"/\").", see=PROVIDERS)
        body = check_openai_request(llm, what, before, model="course-small", see=PROVIDERS)
        if body is None:
            if still_uses_base_url(error):
                fail(STILL_BASE_URL, see=PROVIDERS)
            if error is not None:
                explain_crash(what, error, TASK4)
            fail(f"{what} didn't send anything to the model the checks started, at the address "
                 "in LLM_BASE_URL. Use base_url, key, model = settings() in send().", see=PROVIDERS)
        if error is not None:
            explain_crash(what, error, TASK4)
        expect(value is not None, f"{what} gave back None: return the reply's text.", see=TASK4)
        expect_timeout(what, timeouts)


def test_a_setting_already_in_the_environment_wins():
    """a setting already in the environment wins over .env, as `uv run course live` needs"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(
            env_for(llm, LLM_BASE_URL=DOTENV_DEAD_URL),
            environ={"LLM_BASE_URL": llm.base_url}) as module:
        send = get_function(module, "send")
        what = "send(...) with LLM_BASE_URL already set in the environment"
        before = len(llm.model_requests)
        value, error, printed = attempt(what, send, MESSAGES)
        if len(llm.model_requests) == before:
            if still_uses_base_url(error):
                fail(STILL_BASE_URL, see=PROVIDERS)
            if httpx is not None and isinstance(error, httpx.ConnectError):
                fail(f"{what} sent its request to the LLM_BASE_URL in .env instead. `uv run course "
                     "live` puts its own LLM_BASE_URL in the environment, and a setting already "
                     "there must win over .env. Load your .env files without override=True, "
                     "and read the settings with os.environ[...].",
                     see=KEYS)
            if error is not None:
                explain_crash(what, error, TASK4)
            fail(f"{what} didn't send anything to the LLM_BASE_URL in the environment. Read the "
                 "settings with os.environ[...], after load_dotenv().", see=KEYS)
        if error is not None:
            explain_crash(what, error, TASK4)


def test_a_missing_setting_stops_with_its_name():
    """a setting missing from .env stops send() with an error that names it: no defaults"""
    for missing in ("LLM_MODEL", "LLM_BASE_URL"):
        with fake_llm() as llm:
            env = env_for(llm, **{missing: None})
            with learner(env) as module:
                send = get_function(module, "send")
                what = f"send(...) with no {missing} in .env"
                value, error, printed = attempt(what, send, MESSAGES)
                sent = model_requests(llm)
                if sent:
                    fail(f"{what} still sent a request (asking for the model "
                         f"{sent[-1]['body'].get('model') if sent[-1]['body'] else '?'!r}), so "
                         f"your code has a default for {missing}. Nothing about the provider is "
                         f"written in your code: os.environ[\"{missing}\"] stops with an error when "
                         "it's missing, which is what you want.", see=PROVIDERS)
                if error is None:
                    fail(f"{what} gave back {value!r} instead of stopping with an error.",
                         see=PROVIDERS)
                if missing not in f"{error} {error!r}":
                    fail(f"{what} stopped with {type(error).__name__}: {error}, which doesn't say "
                         f"what's wrong (that {missing} isn't set). If your code has a default for "
                         f"{missing}, take it out: os.environ[\"{missing}\"] raises "
                         f"KeyError: '{missing}'.", see=PROVIDERS)


def test_errors_say_why():
    """when the API says no, send() raises LLMError with the status and the API's reason"""
    cases = [("a wrong key", {"LLM_API_KEY": WRONG_KEY}, "401", "Incorrect API key"),
             ("a model the provider doesn't have", {"LLM_MODEL": "course-giant"}, "404",
              "does not exist")]
    for name, change, status, reason in cases:
        with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm, **change)) as module:
            LLMError = error_class(module)
            send = get_function(module, "send")
            what = f"send(...) with {name}"
            value, error, printed = attempt(what, send, MESSAGES)
            if error is None:
                fail(f"{what} gave back {value!r} instead of raising an error. Check the status "
                     "with response.raise_for_status(), and turn its error into an LLMError.",
                     see=ERRORS)
            if httpx is not None and isinstance(error, httpx.HTTPStatusError):
                fail(f"{what} crashed with httpx's own error: {error}\nCatch it, and raise your "
                     "own: except httpx.HTTPStatusError as err:, then raise LLMError(...) from "
                     "err, with err.response.status_code and err.response.text in the message.",
                     see=ERRORS)
            if not isinstance(error, LLMError):
                explain_crash(what, error, ERRORS)
            message = str(error)
            if WRONG_KEY in message:
                fail(f"{what} raised an error that repeats the key: {message!r}. Never put a key in "
                     "a message: it ends up in logs and bug reports.", see=ERRORS)
            if status not in message:
                fail(f"{what} raised LLMError({message!r}), with no status in it. Put the status "
                     f"code in the message (the API answered {status}): err.response.status_code.",
                     see=ERRORS)
            expect(reason in message,
                   f"{what} raised LLMError({message!r}), but not the API's reason. The reason is in "
                   "the body of the answer: put err.response.text in the message.", see=ERRORS)
