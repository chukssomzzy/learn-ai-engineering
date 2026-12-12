"""llm-basics: the module's checks, driven through the CLI, and the lesson's examples, run for real.

Each mistake variant keeps every other part correct (via llm_basics.write), so the check for the
mistaken task is the one that fails and explains itself.
"""

import ast
import doctest
import json
import re

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_basics
from solutions.llm_basics import PARTS, STUBS, commit_live_run, live_record

MODULE = ROOT / "modules/llm-basics"
OPTIONAL_TASK_FILES = ["test_task7_trim_history_to_fit_a_context_limit.py"]

COUNT = PARTS["count"]
COST = PARTS["call_cost"]
CONV = PARTS["conversation"]
SOFTMAX = PARTS["softmax"]
TOP_P = PARTS["keep_top_p"]
SAMPLE = PARTS["sample"]
MODELS = PARTS["models"]
USAGE = PARTS["usage"]
ESTIMATE = PARTS["estimated_cost"]
TRIM = PARTS["trim_history"]
LIVE = PARTS["live"]

def begin(learner):
    """Start the module (and pass its test quiz)."""
    start(learner, "llm-basics")


def check(learner):
    return course(learner, "check", "llm-basics")


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def reference():
    namespace = {"__file__": str(MODULE / "starter/solution.py"), "__name__": "reference"}
    exec(llm_basics.SOLUTION, namespace)  # noqa: S102 - our own reference code
    return namespace


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


# ---------------------------------------------------------------------------------------------
# The module's files


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == OPTIONAL_TASK_FILES


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_is_the_reference_starter():
    """The starter is word for word what llm_basics.starter() builds: given parts and stubs."""
    assert (MODULE / "starter/solution.py").read_text() == llm_basics.starter()
    assert sorted(p.name for p in (MODULE / "starter").iterdir()) == [".env.example", "recorded_calls.json", "solution.py"]


def test_starter_reads_its_settings_from_the_environment():
    """main() reads the three LLM_ settings (defaults: the fake model), and nothing else holds a key."""
    starter = (MODULE / "starter/solution.py").read_text()
    for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        assert name in starter
    assert starter.index("load_dotenv(MODULE_ENV)") < starter.index("load_dotenv(COURSE_ENV)")
    assert "import openai" not in starter and "anthropic" not in starter
    assert "http://127.0.0.1:8100/v1" in starter and '"course-test-key"' in starter
    assert starter.rstrip().endswith('if __name__ == "__main__" and not sys.flags.interactive:\n    main()')


def test_module_env_example_points_at_the_fake():
    """starter/.env.example becomes work/llm-basics/.env: the fake's settings, nothing real."""
    from dotenv import dotenv_values
    values = dotenv_values(MODULE / "starter/.env.example")
    assert values == {"LLM_BASE_URL": "http://127.0.0.1:8100/v1", "LLM_API_KEY": "course-test-key",
                      "LLM_MODEL": "course-model"}
    lesson = (MODULE / "lesson.md").read_text()
    assert "cp work/llm-basics/.env.example work/llm-basics/.env" in lesson
    assert "cp work/llm-basics/.env.example work/llm-basics/.env" in (MODULE / "starter/.env.example").read_text()


def test_module_env_wins_on_a_plain_run_and_the_live_settings_win_over_both(tmp_path):
    """A plain run asks the model in work/llm-basics/.env even when the top .env names another;
    settings already in the environment (as `course live` sets them) win over both files."""
    import os
    import shutil
    import subprocess
    import sys

    from course.testing import fake_llm
    work = tmp_path / "work/llm-basics"
    work.mkdir(parents=True)
    (work / "solution.py").write_text(llm_basics.SOLUTION)
    shutil.copy(MODULE / "starter/recorded_calls.json", work)
    script = json.loads((MODULE / "fake_llm.json").read_text())
    clean = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
    clean["PYTHONPATH"] = str(ROOT / "src")
    with fake_llm(script, api_key="course-test-key") as module_fake, \
            fake_llm(script, api_key="real-looking-test-key") as top_fake:
        (work / ".env").write_text(f"LLM_BASE_URL={module_fake.base_url}\nLLM_API_KEY=course-test-key\n"
                                   "LLM_MODEL=course-model\n")
        (tmp_path / ".env").write_text(f"LLM_BASE_URL={top_fake.base_url}\n"
                                       "LLM_API_KEY=real-looking-test-key\nLLM_MODEL=course-reasoner\n")
        plain = subprocess.run([sys.executable, str(work / "solution.py")], env=clean, cwd=tmp_path,
                               capture_output=True, text=True, timeout=120)
        assert plain.returncode == 0, plain.stderr
        assert plain.stdout.startswith("course-model says:"), plain.stdout
        live_env = {**clean, "LLM_BASE_URL": top_fake.base_url, "LLM_API_KEY": "real-looking-test-key",
                    "LLM_MODEL": "course-reasoner"}
        live = subprocess.run([sys.executable, str(work / "solution.py")], env=live_env, cwd=tmp_path,
                              capture_output=True, text=True, timeout=120)
        assert live.returncode == 0, live.stderr
        assert "reasoning_tokens: 448" in live.stdout
        assert [r["body"]["model"] for r in module_fake.model_requests] == ["course-model"]
        assert [r["body"]["model"] for r in top_fake.model_requests] == ["course-reasoner"]


@pytest.mark.parametrize("which", ["starter", "reference"])
def test_python_i_never_calls_main(tmp_path, which):
    """`uv run python -i work/llm-basics/solution.py`, which the lesson says to use to try
    functions, must not run main(): no traceback from an unwritten call_model, no request."""
    import os
    import shutil
    import subprocess
    import sys

    from course.testing import fake_llm
    work = tmp_path / "work/llm-basics"
    work.mkdir(parents=True)
    (work / "solution.py").write_text(llm_basics.starter() if which == "starter" else llm_basics.SOLUTION)
    shutil.copy(MODULE / "starter/recorded_calls.json", work)
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
    env["PYTHONPATH"] = str(ROOT / "src")
    with fake_llm(MODULE / "fake_llm.json", api_key="course-test-key") as llm:
        env.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY="course-test-key", LLM_MODEL="course-model")
        r = subprocess.run([sys.executable, "-i", str(work / "solution.py")], input='print(len(CHAT))\n',
                           env=env, cwd=tmp_path, capture_output=True, text=True, timeout=120)
        assert llm.model_requests == []
    assert r.returncode == 0 and "Traceback" not in r.stderr, r.stderr
    assert r.stdout.strip() == "7", r.stdout


def test_curriculum_entry_has_the_live_command():
    import tomllib
    entries = tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
    entry = next(m for m in entries if m["slug"] == "llm-basics")
    assert entry["live"] == "uv run python work/llm-basics/solution.py"
    assert entry["requires"] == ["python-pydantic"] and entry["track"] == "LLM application engineering"


def test_fake_model_script_loads_and_matches_the_lesson():
    """The fake model's script is valid, and main() against it prints what the lesson shows."""
    import contextlib
    import io
    import os

    from course.testing import fake_llm
    lesson = (MODULE / "lesson.md").read_text()
    g = reference()
    with fake_llm(MODULE / "fake_llm.json", api_key="course-test-key") as llm:
        for model in ("course-model", "course-reasoner"):
            out = io.StringIO()
            saved = {k: os.environ.get(k) for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")}
            os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY="course-test-key", LLM_MODEL=model)
            try:
                with contextlib.redirect_stdout(out):
                    g["main"]()
            finally:
                for k, v in saved.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            assert f"```\n{out.getvalue()}```" in lesson, out.getvalue()
        assert [r["body"]["model"] for r in llm.model_requests] == ["course-model", "course-reasoner"]
        assert all(r["auth_ok"] for r in llm.model_requests)


def test_checks_keep_their_own_copies_of_the_given_data(checks):
    g = reference()
    assert checks.PRICES == g["PRICES"]
    assert checks.SCORES == g["SCORES"]
    assert checks.CHAT == g["CHAT"]


def test_recorded_calls_are_consistent():
    """The recorded responses are in OpenAI's Chat Completions shape, and their numbers add up."""
    records = json.loads((MODULE / "starter/recorded_calls.json").read_text())
    assert len(records) == 3
    for r in records:
        request, response = r["request"], r["response"]
        assert set(request) <= {"model", "messages", "reasoning_effort"}
        assert response["object"] == "chat.completion" and response["model"] == request["model"]
        assert response["choices"][0]["message"]["role"] == "assistant"
        usage = response["usage"]
        assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]
        reasoning = usage["completion_tokens_details"]["reasoning_tokens"]
        assert 0 <= reasoning <= usage["completion_tokens"]
        assert request["model"].startswith("example-")
    assert [r["request"].get("reasoning_effort") for r in records] == [None, "high", "low"]
    # The reasoner records are the same question: only the effort (and so the reasoning) differs.
    assert records[1]["request"]["messages"] == records[2]["request"]["messages"]
    assert records[1]["response"]["usage"]["completion_tokens_details"]["reasoning_tokens"] > \
        records[2]["response"]["usage"]["completion_tokens_details"]["reasoning_tokens"] > 0


def lesson_examples():
    """Every >>> example in the lesson after its introduction, with code fences made blank lines."""
    lesson = (MODULE / "lesson.md").read_text()
    body = lesson.split("## What a language model does", 1)[1]
    body = re.sub(r"^```\w*$", "", body, flags=re.MULTILINE)
    return [e for e in doctest.DocTestParser().get_examples(body) if e.source.strip() != "exit()"]


def test_lesson_examples_are_what_python_shows():
    """Run every >>> example in the lesson, in order, at one prompt with the reference loaded."""
    examples = lesson_examples()
    assert len(examples) > 50
    test = doctest.DocTest(examples, reference(), "lesson.md", None, 0, None)
    out = []
    runner = doctest.DocTestRunner(optionflags=doctest.ELLIPSIS)
    runner.run(test, out=out.append)
    assert runner.failures == 0, "".join(out)


def test_lesson_intro_examples_appear_again_where_they_are_tested():
    lesson = (MODULE / "lesson.md").read_text()
    intro, rest = lesson.split("## What a language model does", 1)
    for line in re.findall(r"^>>> (.+)\n(.+)$", intro, re.MULTILINE):
        call, value = line
        assert f">>> {call}\n{value}\n" in rest, call


def test_lesson_numbers_in_prose_match_the_reference():
    g = reference()
    lesson = (MODULE / "lesson.md").read_text()
    records = g["load_recorded"]()
    reasoner = records[1]
    request = reasoner["request"]
    assert g["count_messages"](request["messages"]) == 34
    assert g["count"](reasoner["response"]["choices"][0]["message"]["content"]) == 38
    assert "the question is 34\ntokens, the answer you can read is 38" in lesson
    assert "1,536 of the 1,576. Only 40 tokens" in lesson
    ratio = g["actual_cost"](reasoner["response"]) / g["estimated_cost"](reasoner)
    assert round(ratio) == 34 and "34 times" in lesson
    assert g["reasoning_tokens"](records[2]["response"]) == 192 and "used 192 reasoning tokens" in lesson
    assert "The input grows with every turn: 18, then 54, then 84 tokens." in lesson
    assert "durian comes up\n56 times" in lesson
    assert "ValueError: the system prompt and the newest message are 29 tokens" in lesson


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name


def test_sampling_seeds_are_far_from_any_boundary(checks):
    """A correct sample() may walk the probabilities itself instead of calling rng.choices: the
    two pick the same token unless a draw lands within float rounding of a boundary. The seeds
    the checks and the lesson use stay well clear of every one."""
    import itertools
    import random
    g = reference()
    cases = [({"yes": 0.6, "no": 0.3, "maybe": 0.1}, seed, n) for seed, n in ((1, 1), (7, 30), (8, 30), (2026, 3000))]
    probs = g["keep_top_p"](g["softmax"](g["SCORES"], 1), 1.0)
    cases += [(probs, 0, 1000), (probs, 42, 5)]
    for p, seed, n in cases:
        bounds = list(itertools.accumulate(p.values()))
        rng = random.Random(seed)
        for _ in range(n):
            r = rng.random()
            assert min(abs(r - b) for b in bounds) > 1e-9


# ---------------------------------------------------------------------------------------------
# Through the CLI


def test_unwritten_starter_is_explained(learner):
    begin(learner)
    r = check(learner)
    assert r.returncode == 1
    assert "count() isn't written yet. Replace its `raise NotImplementedError` line" in r.stdout
    assert "Task 1: Count tokens" in r.stdout


def test_reference_solution_passes_every_task(learner):
    begin(learner)
    llm_basics.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout
    assert "Task 5: Read the real cost from a reasoning model's usage" in r.stdout
    assert "✓ Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Trim history to fit a context limit" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    begin(learner)
    llm_basics.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "trim_history() isn't written yet" in r.stdout


def test_each_task_passes_with_only_the_tasks_before_it(learner):
    """Task by task, as the lesson builds it: later stubs don't break earlier tasks' checks."""
    begin(learner)
    commit_live_run(learner)
    names = list(PARTS)
    done_after = {1: "count", 2: "call_cost", 3: "conversation", 4: "sample", 5: "estimated_cost",
                  6: "live"}
    for task, last in done_after.items():
        upto = names.index(last) + 1
        llm_basics.write(learner, **{n: STUBS[n] for n in names[upto:]})
        r = check(learner)
        assert f"✓ Task {task}:" in r.stdout, r.stdout


def test_a_file_that_crashes_on_load_is_explained(learner):
    begin(learner)
    llm_basics.write(learner, extra="\nprint(count(text))\n")
    r = check(learner)
    assert r.returncode == 1 and "crashed while loading: NameError" in r.stdout, r.stdout


# Each entry: (parts to replace, message(s) that must be shown).
MISTAKES = {
    # Task 1
    "count_characters": (dict(count=swap(COUNT, "return count_tokens(text)", "return len(text)")),
                         ("that's the number of characters",)),
    "count_words": (dict(count=swap(COUNT, "return count_tokens(text)", "return len(text.split())")),
                    ("that's the number of words",)),
    "count_rule_of_thumb": (dict(count=swap(COUNT, "return count_tokens(text)", "return len(text) // 4")),
                            ("4-characters-a-token rule of thumb",)),
    "count_list_of_tokens": (dict(count=swap(COUNT, "return count_tokens(text)",
                                             "return load_tokenizer().encode(text).tokens")),
                             ("gave back a list",)),
    "count_encoding": (dict(count=swap(COUNT, "return count_tokens(text)", "return load_tokenizer().encode(text)")),
                       ("the tokenizer's Encoding",)),
    "count_prints": (dict(count=swap(COUNT, "return count_tokens(text)", "print(count_tokens(text))")),
                     ("printed '4' and gave back None",)),
    # Task 2
    "cost_per_token": (dict(call_cost=swap(COST, " / 1_000_000", "")),
                       ("a million times too much",)),
    "cost_per_thousand": (dict(call_cost=swap(COST, "/ 1_000_000", "/ 1000")),
                          ("a thousand times too much",)),
    "cost_swapped": (dict(call_cost=swap(COST, 'input_tokens * price["input"] + output_tokens * price["output"]',
                                         'input_tokens * price["output"] + output_tokens * price["input"]')),
                     ("the input and output prices are swapped",)),
    "cost_one_price": (dict(call_cost=swap(COST, 'output_tokens * price["output"]', 'output_tokens * price["input"]')),
                       ("it used one price for all the tokens",)),
    "cost_rounded": (dict(call_cost=swap(COST, "return (input_tokens", "return round((input_tokens").replace(
        "/ 1_000_000\n", "/ 1_000_000, 4)\n")), ("rounded",)),
    "cost_text": (dict(call_cost=swap(COST, "    return (input_tokens", "    return f\"${(input_tokens").replace(
        "/ 1_000_000\n", "/ 1_000_000}\"\n")), ("gave back the text",)),
    "cost_key_error": (dict(call_cost=swap(COST, '''    if model not in PRICES:
        raise ValueError(f"no price for model {model!r}")
''', "")), ("crashed with KeyError", "raise ValueError")),
    "cost_plain_exception": (dict(call_cost=swap(COST, 'raise ValueError(f"no price', 'raise Exception(f"no price')),
                             ("raised Exception", "Raise a ValueError instead")),
    "cost_error_without_model": (dict(call_cost=swap(COST, 'f"no price for model {model!r}"', '"unknown model"')),
                                 ("Name the model in the message",)),
    "cost_prices_changed": (dict(header=swap(llm_basics.HEADER, '"input": 0.15', '"input": 0.2')),
                            ("PRICES in your file isn't the table the starter gave you",)),
    # Task 3
    "messages_whole_dicts": (dict(conversation=swap(CONV, 'total += count(message["content"])',
                                                    "total += count(str(message))")),
                             ("it counted each whole dictionary",)),
    "messages_last_only": (dict(conversation=swap(CONV, '''    total = 0
    for message in messages:
        total += count(message["content"])
    return total''', '''    if not messages:
        return 0
    return count(messages[-1]["content"])''')), ("only the last message",)),
    "messages_string_indices": (dict(conversation=swap(CONV, '''    for message in messages:
        total += count(message["content"])''', '''    for message in messages:
        total += count(message["content"]["text"])''')), ("Each message is a dictionary",)),
    "turns_newest_only": (dict(conversation=swap(CONV, "count_messages(messages[:i])",
                                                 'count(messages[i - 1]["content"])')),
                          ("the input is only the newest question", "WHOLE history")),
    "turns_with_reply": (dict(conversation=swap(CONV, "count_messages(messages[:i])", "count_messages(messages[:i + 1])")),
                         ("the input includes the reply itself",)),
    "turns_no_replies": (dict(conversation=swap(CONV, "count_messages(messages[:i])",
                                                'count_messages([m for m in messages[:i] if m["role"] != "assistant"])')),
                         ("leaves out the model's earlier replies",)),
    "turns_no_system": (dict(conversation=swap(CONV, "count_messages(messages[:i])",
                                               'count_messages([m for m in messages[:i] if m["role"] != "system"])')),
                        ("leaves out the system prompt",)),
    "turns_every_message": (dict(conversation=swap(CONV, '''        if message["role"] == "assistant":
            turns.append(''', '''        if True:
            turns.append(''')), ("pairs, but the chat has",)),
    "conversation_last_call": (dict(conversation=swap(CONV, '''    total = 0
    for input_tokens, output_tokens in turn_tokens(messages):
        total += call_cost(model, input_tokens, output_tokens)
    return total''', '''    input_tokens, output_tokens = turn_tokens(messages)[-1]
    return call_cost(model, input_tokens, output_tokens)''')), ("the cost of the LAST call only",)),
    # Task 4
    "softmax_zero_division": (dict(softmax=swap(SOFTMAX, '''    if temperature == 0:
        best = max(scores, key=scores.get)
        return {token: 1.0 if token == best else 0.0 for token in scores}
''', "")), ("ZeroDivisionError: you can't divide by a temperature of 0",)),
    "softmax_no_temperature": (dict(softmax=swap(SOFTMAX, "math.exp(score / temperature)", "math.exp(score)")),
                               ("the temperature changed nothing",)),
    "softmax_exp_then_divide": (dict(softmax=swap(SOFTMAX, "math.exp(score / temperature)", "math.exp(score) / temperature")),
                                ("the temperature changed nothing",)),
    "softmax_multiplied": (dict(softmax=swap(SOFTMAX, "math.exp(score / temperature)", "math.exp(score * temperature)")),
                           ("it multiplied by the temperature",)),
    "softmax_not_normalised": (dict(softmax=swap(SOFTMAX, "{token: weight / total for", "{token: weight for")),
                               ("add up to", "not 1")),
    "softmax_rounded": (dict(softmax=swap(SOFTMAX, "weight / total for", "round(weight / total, 3) for")),
                        ("rounded probabilities",)),
    "softmax_list": (dict(softmax=swap(SOFTMAX, "    return {token: weight / total for token, weight in weights.items()}",
                                       "    return [weight / total for weight in weights.values()]")),
                     ("gave back a list",)),
    "softmax_zero_wrong": (dict(softmax=swap(SOFTMAX, "1.0 if token == best else 0.0", "0.2")),
                           ("Temperature 0 means \"always the top token\"",)),
    "top_p_strictly_more": (dict(keep_top_p=swap(TOP_P, "if total >= top_p:", "if total > top_p:")),
                            ("one token too many", ">=, not >")),
    "top_p_not_rescaled": (dict(keep_top_p=swap(TOP_P, "{token: p / total for", "{token: p for")),
                           ("Scale them so they add up to 1 again",)),
    "top_p_drops_crossing_token": (dict(keep_top_p=swap(TOP_P, '''        kept[token] = p
        total += p
        if total >= top_p:
            break''', '''        if total + p > top_p:
            break
        kept[token] = p
        total += p''')), ("kept ['mango'], but the token that takes the total to top_p is kept too",)),
    "top_p_drops_crossing_token_but_keeps_one": (dict(keep_top_p=swap(TOP_P, '''        kept[token] = p
        total += p
        if total >= top_p:
            break''', '''        if kept and total + p > top_p:
            break
        kept[token] = p
        total += p''')), ("the token that takes the total to top_p is kept",)),
    "top_p_unsorted": (dict(keep_top_p=swap(TOP_P, "sorted(probs.items(), key=lambda pair: pair[1], reverse=True)",
                                            "probs.items()")), ("not the most likely",)),
    "top_p_lowest_first": (dict(keep_top_p=swap(TOP_P, "key=lambda pair: pair[1], reverse=True", "key=lambda pair: pair[1]")),
                           ("should be",)),
    "top_p_changes_input": (dict(keep_top_p='''

def keep_top_p(probs, top_p):
    total = 0
    for token, p in sorted(probs.items(), key=lambda pair: pair[1], reverse=True):
        total += p
        if total >= top_p:
            break
    for name in list(probs):
        if probs[name] < p:
            del probs[name]
    for name in probs:
        probs[name] = probs[name] / total
    return probs
'''), ("changed the dictionary it was given",)),
    "top_p_wrong_order": (dict(keep_top_p=swap(TOP_P, "    return {token: p / total for token, p in kept.items()}",
                                               "    return {token: kept[token] / total for token in sorted(kept)}")),
                          ("highest first",)),
    "sample_crashes_midway": (dict(sample=swap(SAMPLE, "    return rng.choices(",
                                               "    if rng.random() < 0.05:\n        raise TypeError(\"boom\")\n"
                                               "    return rng.choices(")),
                              ("crashed with TypeError: boom", "good draws")),
    "sample_list": (dict(sample=swap(SAMPLE, ")[0]", ")")), ("gave back a list", "[0]")),
    "sample_global_random": (dict(sample=swap(SAMPLE, "rng.choices(", "random.choices(")),
                             ("two rngs made with the same seed", "rng.choices(...)")),
    "sample_always_top": (dict(sample=swap(SAMPLE, "rng.choices(list(probs), weights=list(probs.values()))[0]",
                                           "max(probs, key=probs.get)")), ("every time",)),
    "sample_ignores_weights": (dict(sample=swap(SAMPLE, "rng.choices(list(probs), weights=list(probs.values()))[0]",
                                                "rng.choice(list(probs))")), ("about equally often",)),
    "sample_calls_rng": (dict(sample=swap(SAMPLE, "rng.choices(list(probs), weights=list(probs.values()))[0]",
                                          "rng(list(probs))")), ("rng is already a random number generator",)),
    # Task 5
    "usage_no_models": (dict(models=STUBS["models"]), ("I can't find a class called CompletionTokensDetails",)),
    "usage_not_pydantic": (dict(models=swap(MODELS, "class Usage(BaseModel):", "class Usage:")),
                           ("Usage should be a Pydantic model",)),
    "usage_details_required": (dict(models=swap(MODELS, "CompletionTokensDetails | None = None", "CompletionTokensDetails")),
                               ("It's optional", "| None = None")),
    "usage_details_none_not_allowed": (dict(models=swap(MODELS, "CompletionTokensDetails | None = None",
                                                        "CompletionTokensDetails = CompletionTokensDetails()")),
                                       ("It's optional",)),
    "usage_details_order": (dict(models='''

class Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int | None = None
    completion_tokens_details: CompletionTokensDetails | None = None


class CompletionTokensDetails(BaseModel):
    reasoning_tokens: int | None = None
'''), ("Write class CompletionTokensDetails ABOVE class Usage",)),
    "usage_reasoning_not_nullable": (dict(models=swap(MODELS, "reasoning_tokens: int | None = None",
                                                      "reasoning_tokens: int = 0")),
                                     ("about reasoning_tokens", "null", "int | None = None")),
    "usage_reasoning_required": (dict(models=swap(MODELS, "reasoning_tokens: int | None = None",
                                                  "reasoning_tokens: int | None")),
                                 ("about reasoning_tokens", "int | None = None")),
    "usage_total_required": (dict(models=swap(MODELS, "total_tokens: int | None = None", "total_tokens: int")),
                             ("about total_tokens", "leaves it out")),
    "usage_returns_dict": (dict(usage=swap(USAGE, 'return Usage.model_validate(response["usage"])', 'return response["usage"]')),
                           ("gave back a dictionary",)),
    "usage_positional": (dict(usage=swap(USAGE, 'Usage.model_validate(response["usage"])', 'Usage(response["usage"])')),
                         ("Usage.model_validate",)),
    "actual_double_counts_reasoning": (dict(usage=swap(USAGE, "usage.prompt_tokens, usage.completion_tokens)",
                                                       "usage.prompt_tokens, usage.completion_tokens + reasoning_tokens(response))")),
                                       ("counted the reasoning tokens twice",)),
    "actual_leaves_out_reasoning": (dict(usage=swap(USAGE, "usage.prompt_tokens, usage.completion_tokens)",
                                                    "usage.prompt_tokens, usage.completion_tokens - reasoning_tokens(response))")),
                                    ("it left the reasoning tokens out",)),
    "actual_total_one_price": (dict(usage=swap(USAGE, "usage.prompt_tokens, usage.completion_tokens)",
                                               "0, usage.total_tokens)")), ("priced total_tokens at one price",)),
    "actual_hard_coded_model": (dict(usage=swap(USAGE, 'call_cost(response["model"]', 'call_cost("example-reasoner"')),
                                ("Use the response's own model",)),
    "reasoning_none_details": (dict(usage=swap(USAGE, '''    if details is None or details.reasoning_tokens is None:
        return 0
''', "")), ("Check first: if usage.completion_tokens_details is None",)),
    "reasoning_null_returned": (dict(usage=swap(USAGE, "if details is None or details.reasoning_tokens is None:",
                                                "if details is None:")),
                                ("gave back None", "doesn't report its reasoning tokens")),
    "reasoning_from_dict": (dict(usage=swap(USAGE, '''    details = read_usage(response).completion_tokens_details
    if details is None or details.reasoning_tokens is None:
        return 0
    return details.reasoning_tokens''', '''    return response["usage"]["completion_tokens_details"]["reasoning_tokens"]''')),
                            ("Read it through your Usage model",)),
    "estimate_uses_usage": (dict(estimated_cost=swap(ESTIMATE, 'count_messages(request["messages"]), count(reply)',
                                                     'record["response"]["usage"]["prompt_tokens"], '
                                                     'record["response"]["usage"]["completion_tokens"]')),
                            ("the REAL cost, from usage",)),
    "estimate_last_message": (dict(estimated_cost=swap(ESTIMATE, 'count_messages(request["messages"])',
                                                       'count(request["messages"][-1]["content"])')),
                              ("counted only the last message of the request",)),
    "estimate_swapped": (dict(estimated_cost=swap(ESTIMATE, 'count_messages(request["messages"]), count(reply)',
                                                  'count(reply), count_messages(request["messages"])')),
                         ("input and output are swapped",)),
    # Task 6
    "main_sends_two_requests": (dict(header=swap(llm_basics.HEADER, "    response = call_model(base_url, key, model, messages)\n",
                                                 "    call_model(base_url, key, model, messages)\n"
                                                 "    response = call_model(base_url, key, model, messages)\n")),
                                ("sent 2 request(s)", "course-reasoner")),
    "compare_none_content": (dict(live=swap(LIVE, '["content"] or ""', '["content"]')),
                             ("content is None", 'or ""')),
    "compare_reads_the_dict": (dict(live=swap(LIVE, '"reasoning_tokens": reasoning_tokens(response)',
                                              '"reasoning_tokens": response["usage"]["completion_tokens_details"]'
                                              '["reasoning_tokens"]')),
                               ("Real providers leave parts of usage out", "reasoning_tokens(response)")),
    "compare_wrong_keys":(dict(live=swap(LIVE, '"real_output": usage.completion_tokens',
                                          '"real output": usage.completion_tokens')),
                           ("it should have exactly",)),
    "compare_visible_output_only": (dict(live=swap(LIVE, '"real_output": usage.completion_tokens',
                                                   '"real_output": usage.completion_tokens - reasoning_tokens(response)')),
                                    ("real_output", "reasoning included")),
}

OPTIONAL_MISTAKES = {
    "trim_drops_system": (dict(trim_history='''

def trim_history(messages, limit):
    rest = list(messages)
    while len(rest) > 1 and count_messages(rest) > limit:
        rest.pop(0)
    if count_messages(rest) > limit:
        raise ValueError("too long")
    return rest
'''), ("dropped the system prompt",)),
    "trim_drops_newest": (dict(trim_history=swap(TRIM, "        rest.pop(0)\n", "        rest.pop()\n")),
                          ("dropped the newest message",)),
    "trim_changes_input": (dict(trim_history=swap(TRIM, "    rest = list(messages)\n", "    rest = messages\n")),
                           ("changed the list it was given",)),
    "trim_off_by_one": (dict(trim_history=swap(TRIM, "count_messages(system + rest) > limit:\n        rest.pop(0)",
                                               "count_messages(system + rest) >= limit:\n        rest.pop(0)")),
                        ("fit a limit of", "exactly")),
    "trim_never_raises": (dict(trim_history=swap(TRIM, '''    if count_messages(system + rest) > limit:
        raise ValueError(f"the system prompt and the newest message are {count_messages(system + rest)} "
                         f"tokens, more than the limit of {limit}")
''', "")), ("Raise a ValueError that says",)),
    "trim_plain_exception": (dict(trim_history=swap(TRIM, "raise ValueError(", "raise Exception(")),
                             ("raised Exception", "Raise a ValueError instead")),
    "trim_drops_too_many": (dict(trim_history=swap(TRIM, "        rest.pop(0)\n", "        rest.pop(0)\n        rest = rest[1:] if len(rest) > 1 else rest\n")),
                            ("only the oldest should be",)),
}


def test_an_unwritten_helper_is_named_not_the_function_that_called_it(checks):
    from course.testing import FriendlyFailure

    def compare():
        raise NotImplementedError

    def main():
        compare()

    with pytest.raises(FriendlyFailure) as caught:
        checks.run(main)
    assert "compare() isn't written yet" in str(caught.value)


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, messages = MISTAKES[name]
    begin(learner)
    llm_basics.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    replace, messages = OPTIONAL_MISTAKES[name]
    begin(learner)
    llm_basics.write(learner, **replace)
    commit_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the parts must pass too.
    dict(count='''

def count(text):
    tok = load_tokenizer()
    return len(tok.encode(text).ids)
''', call_cost='''

def call_cost(model, input_tokens, output_tokens):
    try:
        price = PRICES[model]
    except KeyError:
        raise ValueError(f"{model} isn't in the price table") from None
    input_cost = input_tokens / 1_000_000 * price["input"]
    output_cost = output_tokens / 1_000_000 * price["output"]
    return input_cost + output_cost
'''),
    dict(conversation='''

def count_messages(messages):
    return sum(count(m["content"]) for m in messages)


def turn_tokens(messages):
    turns = []
    sent = []
    for message in messages:
        if message["role"] == "assistant":
            turns.append([count_messages(sent), count(message["content"])])
        sent.append(message)
    return turns


def conversation_cost(model, messages):
    return sum(call_cost(model, i, o) for i, o in turn_tokens(messages))
'''),
    # A sample() that walks the probabilities itself, with one rng.random() draw.
    dict(softmax='''

def softmax(scores, temperature):
    if not temperature:
        top = max(scores.values())
        return {token: float(score == top) for token, score in scores.items()}
    biggest = max(scores.values())
    weights = {token: math.exp((score - biggest) / temperature) for token, score in scores.items()}
    total = sum(weights.values())
    return {token: weight / total for token, weight in weights.items()}
''', keep_top_p='''

def keep_top_p(probs, top_p):
    ordered = sorted(probs, key=probs.get, reverse=True)
    kept = []
    for token in ordered:
        kept.append(token)
        if sum(probs[t] for t in kept) >= top_p:
            break
    total = sum(probs[t] for t in kept)
    return {t: probs[t] / total for t in kept}
''', sample='''

def sample(probs, rng):
    r = rng.random()
    running = 0.0
    for token, p in probs.items():
        running += p
        if r < running:
            return token
    return token
'''),
    dict(models='''

class CompletionTokensDetails(BaseModel):
    reasoning_tokens: int | None = 0
    accepted_prediction_tokens: int | None = 0


class Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int = 0
    completion_tokens_details: CompletionTokensDetails | None = None
''', usage='''

def read_usage(response: dict) -> Usage:
    return Usage(**response["usage"])


def actual_cost(response: dict) -> float:
    usage = read_usage(response)
    model = response["model"]
    return call_cost(model, input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens)


def reasoning_tokens(response: dict) -> int:
    usage = read_usage(response)
    if usage.completion_tokens_details:
        return usage.completion_tokens_details.reasoning_tokens or 0
    return 0
''', estimated_cost='''

def estimated_cost(record):
    messages = record["request"]["messages"]
    choice = record["response"]["choices"][0]
    return call_cost(record["response"]["model"], count_messages(messages), count(choice["message"]["content"]))
'''),
    dict(trim_history='''

def trim_history(messages, limit):
    keep_first = 1 if messages and messages[0]["role"] == "system" else 0
    head = messages[:keep_first]
    for start in range(keep_first, len(messages)):
        candidate = head + messages[start:]
        if count_messages(candidate) <= limit:
            return candidate
    raise ValueError(f"even the last message is over {limit} tokens")
'''),
])
def test_other_correct_solutions_pass(learner, code):
    begin(learner)
    llm_basics.write(learner, **code)
    commit_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout



# ---------------------------------------------------------------------------------------------
# Task 6: the key and the live run, checked through a live_run.json built here (the live command
# itself is never run by these tests).

def test_task6_passes_with_a_committed_live_run(learner):
    begin(learner)
    llm_basics.solve_required(learner)
    r = check(learner)
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout


def task6_failure(learner):
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "✓ Task 5:" in r.stdout
    return r.stdout


def test_no_live_run_yet(learner):
    begin(learner)
    llm_basics.write(learner)
    (learner / ".gitignore").write_text((learner / ".gitignore").read_text() + "\n.env\n")
    commit_all(learner, "work")
    out = task6_failure(learner)
    assert "live_run.json" in out


def test_live_run_not_committed(learner):
    begin(learner)
    llm_basics.write(learner)
    commit_live_run(learner, commit=False)
    out = task6_failure(learner)
    assert "live_run.json" in out


@pytest.mark.parametrize("record", [
    live_record(model="course-model"),            # made on the fake model
    live_record(status=429),                      # no successful call
    {"slug": "llm-basics", "calls": "nope"},      # not a record
])
def test_invalid_live_run_is_refused(learner, record):
    begin(learner)
    llm_basics.write(learner)
    commit_live_run(learner, record)
    task6_failure(learner)


def test_live_run_that_is_not_json_is_refused(learner):
    begin(learner)
    llm_basics.write(learner)
    commit_live_run(learner)
    (learner / "work/llm-basics/live_run.json").write_text("{not json")
    commit_all(learner, "broken")
    task6_failure(learner)


def test_live_run_without_usage_is_explained(learner):
    begin(learner)
    llm_basics.write(learner)
    commit_live_run(learner, live_record(usage=None))
    out = task6_failure(learner)
    assert "no usage numbers in it" in out


def test_env_not_ignored_is_explained(learner):
    begin(learner)
    llm_basics.write(learner)
    commit_live_run(learner)
    gitignore = learner / ".gitignore"
    gitignore.write_text("\n".join(l for l in gitignore.read_text().splitlines() if l != ".env") + "\n")
    commit_all(learner, "forget .env")
    out = task6_failure(learner)
    assert "Git doesn't ignore .env yet" in out


def test_tracked_env_is_explained(learner):
    begin(learner)
    llm_basics.write(learner)
    commit_live_run(learner)
    (learner / ".env").write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", ".env")
    commit_all(learner, "oops")
    out = task6_failure(learner)
    assert "Git is tracking .env" in out


def test_committed_key_is_explained(learner):
    begin(learner)
    llm_basics.write(learner)
    commit_live_run(learner)
    fake_key = "sk-" + "proj-" + "A1b2C3d4E5f6G7h8I9j0" * 2   # built from pieces: never a real key
    (learner / "work/llm-basics/notes.txt").write_text(f"my key: {fake_key}\n")
    commit_all(learner, "oops")
    out = task6_failure(learner)
    assert "looks like an OpenAI key" in out and fake_key not in out



@pytest.mark.parametrize("usage, last_line", [
    ({"prompt_tokens": 11, "completion_tokens": 29, "total_tokens": 40},
     "  (The provider didn't report reasoning tokens, so 0 means 'not reported'.)"),
    ({"prompt_tokens": 11, "completion_tokens": 29, "completion_tokens_details": {"reasoning_tokens": None}},
     "  (The provider didn't report reasoning tokens, so 0 means 'not reported'.)"),
    ({"prompt_tokens": 11, "completion_tokens": 29, "completion_tokens_details": None},
     "  (The provider didn't report reasoning tokens, so 0 means 'not reported'.)"),
    ({"prompt_tokens": 11, "completion_tokens": 431, "completion_tokens_details": {"reasoning_tokens": 402}},
     "  reasoning_tokens: 402"),
    (None, "  The provider sent no usage, so there are no real counts to compare."),
])
def test_main_never_crashes_on_a_providers_usage(usage, last_line):
    """Real providers leave fields out or send null: main() (with the reference compare) prints
    the numbers it has, says when reasoning tokens weren't reported, and never crashes."""
    import contextlib
    import io

    g = reference()
    reply = {"model": "some-provider-model", "choices": [{"message": {"content": "Blue light scatters."}}]}
    if usage is not None:
        reply["usage"] = usage
    g["call_model"] = lambda base_url, key, model, messages: reply
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        g["main"]()
    lines = out.getvalue().splitlines()
    assert lines[0] == "some-provider-model says: Blue light scatters."
    assert lines[-1] == last_line, lines
    if usage is not None:
        assert "  reasoning_tokens: " + ("402" if "402" in last_line else "0") in lines
