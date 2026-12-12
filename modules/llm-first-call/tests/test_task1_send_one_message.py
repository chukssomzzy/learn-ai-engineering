"""Send one message"""

import re

from _checks import (
    CHECK_KEY, COURSE_KEY, DRY, ERROR, GITIGNORE, KEY_DRY, KEY_ERROR, KEYS, READ_REPLY, SLUG, TASK1,
    attempt, call_and_check, env_file_values, explain_crash, expect_text, fake_llm, get_function,
    git_here, learner, mask, model_requests, source,
)

from course.testing import expect, expect_env_not_tracked, expect_no_keys_committed, fail, work_root

ROOT_KEY = "root-key-from-the-course-folder"  # the key the checks put in the course folder's .env
MODULE_ENV = f"work/{SLUG}/.env"


def test_env_stays_out_of_git():
    """Git ignores both .env files, keeps .env.example, and tracks no .env file"""
    expect_env_not_tracked(see=GITIGNORE)
    for path in (MODULE_ENV, ".env"):
        probe = git_here("check-ignore", "-v", "--no-index", "--", path)
        if probe.returncode == 128:
            fail(f"I couldn't ask git whether {path} is ignored: {probe.stderr.strip()}",
                 see=GITIGNORE)
        if probe.returncode != 0:
            fail(f"Git doesn't ignore {path}, so `git add -A` would commit your key. The course's "
                 ".gitignore (at the top of the course folder, next to curriculum.toml) should "
                 "have a line .env, on its own, which covers every .env in every folder. Add it "
                 f"back, then check with: git check-ignore -v {path}", see=GITIGNORE)
        rule_file = probe.stdout.split(":", 1)[0]
        if rule_file.startswith(("/", "~", ".git/")):
            fail(f"Git ignores {path} only because of a setting on your own computer "
                 f"({rule_file}), not because of the course's .gitignore, so a copy of your "
                 "repository elsewhere (on GitHub, or a classmate's computer) wouldn't. Add a line "
                 ".env to the .gitignore at the top of the course folder.", see=GITIGNORE)
    example = git_here("check-ignore", "-q", "--no-index", "--", f"work/{SLUG}/.env.example")
    expect(example.returncode != 0,
           "Your .gitignore ignores .env.example too (a pattern like .env* matches both). "
           ".env.example holds no secrets and shows others which settings to make, so it's "
           "committed: write the line as just .env", see=GITIGNORE)
    expect_no_keys_committed(see=KEYS)


def test_send_one_message():
    """send() sends one message, with the key from .env, and gives back the reply's text"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner({"LLM_API_KEY": CHECK_KEY,
                                                      "LLM_BASE_URL": llm.base_url,
                                                      "LLM_MODEL": "course-model"},
                                                     base_url=llm.base_url) as module:
        earlier = {"role": "user", "content": "Hi. I have a question."}
        for messages, want in (([{"role": "user", "content": ERROR}], DRY),
                               ([earlier, {"role": "user", "content": KEY_ERROR}], KEY_DRY)):
            what = f"send({messages!r})"
            value, printed, body = call_and_check(module, llm, "send", (messages,), what, TASK1)
            if body["messages"] != messages:
                fail(f"{what} sent the messages {str(body['messages'])[:200]}. Send the list it was "
                     "given, as it is: json={\"model\": MODEL, \"messages\": messages}.", see=TASK1)
            expect_text(what, value, printed, want, READ_REPLY)


def sent_key(llm, module, what):
    """The key send() sent (None if it sent nothing), and the error it raised, if any."""
    send = get_function(module, "send")
    before = len(llm.model_requests)
    value, error, printed = attempt(what, send, [{"role": "user", "content": ERROR}])
    sent = llm.model_requests[before:]
    return (sent[-1]["key"] if sent else None), error


def test_both_env_files_are_read_module_first():
    """the module's .env comes first, and the course folder's .env fills in what it lacks"""
    module_env = {"LLM_BASE_URL": "", "LLM_API_KEY": CHECK_KEY, "LLM_MODEL": "course-model"}
    root_env = {"LLM_BASE_URL": "", "LLM_API_KEY": ROOT_KEY, "LLM_MODEL": "course-small"}
    with fake_llm() as llm:
        module_env["LLM_BASE_URL"] = root_env["LLM_BASE_URL"] = llm.base_url
        with learner(module_env, base_url=llm.base_url, root_env=root_env) as module:
            what = f"send(...) with a key in {MODULE_ENV} and another in the course folder's .env"
            key, error = sent_key(llm, module, what)
            if key == mask(ROOT_KEY) and "override=True" in source():
                fail(f"{what} sent the course folder's key: with override=True, the second "
                     ".env overwrites the first. Take override=True out. A setting that's "
                     "already loaded must win, so plain runs keep talking to the fake model, and "
                     "`uv run course live` can put its own settings in front.", see=KEYS)
            if key == mask(ROOT_KEY):
                fail(f"{what} sent the course folder's key. Load this module's .env FIRST: "
                     "load_dotenv(HERE / \".env\"), then load_dotenv(HERE.parent.parent / "
                     "\".env\"). A setting that's already loaded isn't overwritten, so the first "
                     "file wins, and plain runs keep talking to the fake model.", see=KEYS)
            if key != mask(CHECK_KEY):
                if error is not None:
                    explain_crash(what, error, TASK1)
                fail(f"{what} didn't send the key from {MODULE_ENV}. Load it first, with "
                     "load_dotenv(HERE / \".env\"), and read the key with "
                     "os.environ[\"LLM_API_KEY\"].", see=KEYS)
        no_key = {k: v for k, v in module_env.items() if k != "LLM_API_KEY"}
        with learner(no_key, base_url=llm.base_url, root_env=root_env) as module:
            what = (f"send(...) with no LLM_API_KEY in {MODULE_ENV}, and one in the course "
                    "folder's .env")
            key, error = sent_key(llm, module, what)
            if key != mask(ROOT_KEY):
                if error is not None and "LLM_" in f"{error!r}":
                    fail(f"{what} stopped with {type(error).__name__}: {error}. Your code reads only "
                         f"{MODULE_ENV}: load the course folder's .env too, after it, with "
                         "load_dotenv(HERE.parent.parent / \".env\"). That's where your real "
                         "provider's settings go in Task 6.", see=KEYS)
                if error is not None:
                    explain_crash(what, error, TASK1)
                fail(f"{what} didn't send the key from the course folder's .env. Load it, after "
                     "this module's: load_dotenv(HERE.parent.parent / \".env\").", see=KEYS)


def test_no_key_no_request():
    """with no LLM_API_KEY in .env, send() stops instead of sending a key written in the code"""
    with fake_llm() as llm, learner({"LLM_BASE_URL": llm.base_url, "LLM_MODEL": "course-model"},
                                    base_url=llm.base_url) as module:
        send = get_function(module, "send")
        what = "send(...) with no LLM_API_KEY in .env"
        value, error, printed = attempt(what, send, [{"role": "user", "content": ERROR}])
        sent = model_requests(llm)
        if sent and sent[-1]["key"] == mask("None") and re.search(r"getenv\(|environ\.get\(",
                                                                    source()):
            fail(f"{what} still sent a request, with the key None: os.getenv(...) and "
                 "os.environ.get(...) give back None when the setting is missing, and "
                 "f\"Bearer {key}\" turned that into the text None. Use os.environ[\"LLM_API_KEY\"], "
                 "which stops with KeyError: 'LLM_API_KEY' when it's missing.", see=KEYS)
        if sent and sent[-1]["key"]:
            fail(f"{what} still sent a key (one ending in {sent[-1]['key']!r}), so it's written in "
                 "your code, maybe as a default: os.environ.get(\"LLM_API_KEY\", \"...\"). A key "
                 "lives only in .env. Use os.environ[\"LLM_API_KEY\"], which stops with an error "
                 "when it's missing.", see=KEYS)
        expect(error is not None or not sent,
               f"{what} gave back {value!r} instead of stopping with an error.", see=KEYS)
    # The learner's own real key, if they have one in the course folder's .env, must not be in
    # their code.
    real = env_file_values(work_root() / ".env").get("LLM_API_KEY", "")
    if len(real) >= 8 and real != COURSE_KEY and re.search(re.escape(real), source()):
        fail("The key from your .env is written in work/llm-first-call/solution.py too. "
             "solution.py is committed to Git, so the key would be on GitHub. Take it out: your "
             "code reads it with os.environ[\"LLM_API_KEY\"].", see=KEYS)
