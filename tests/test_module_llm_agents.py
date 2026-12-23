"""llm-agents: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_agents.write), so the check for the
mistaken task is the one that fails and explains itself. The agent searches the lessons with the
course's embedding model: `warm` puts every vector the checks and examples need into the course
folder's embedding cache first, and each learner copy takes that cache with it, so a check run
never loads the model at all.
"""

import ast
import json
import os
import re
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_agents as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-agents"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
CACHE = ROOT / ".cache" / "course-embeddings"
TASK_TITLES = ["Make a plan", "Act with tools", "Keep state", "Stop when done", "Run an agent eval",
               "Run it on a real model"]


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def script_queries() -> list[str]:
    queries = []
    for rule in load_script(SCRIPT)["rules"]:
        reply = rule.get("reply") or {}
        for variant in reply.get("variants", [reply]):
            for call in variant.get("tool_calls", []):
                if call["name"] == "search_lessons":
                    queries.append(call["arguments"]["query"])
    return queries


@pytest.fixture(scope="module")
def warm():
    """Every vector the checks and the lesson need, in the course folder's embedding cache."""
    sys.path.insert(0, str(MODULE / "starter"))
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("llm_agents_index", MODULE / "starter/index.py")
        index = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(index)
    finally:
        sys.path.remove(str(MODULE / "starter"))
    from course.embeddings import embed_cached
    chunks = [c for lesson in index.load_lessons(ROOT / "data/course-lessons.jsonl")
              for c in index.chunk_lesson(lesson)]
    extra = ["How do I undo my last commit?", "stash", "git stash", "git stash pop"]
    embed_cached([c["text"] for c in chunks] + script_queries() + extra, folder=CACHE)
    return CACHE


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 8
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task7_add_a_step_budget_and_a_final_report.py",
                        "test_task8_measure_passk.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starters_have_every_stub():
    for name in sol.AGENT_CODE:
        assert sol.AGENT_STARTER.count(sol.AGENT_STUBS[name]) == 1, name
    assert set(sol.AGENT_STUBS) == set(sol.AGENT_CODE) | {"run_agent"}
    assert set(sol.EVALS_STUBS) == set(sol.EVALS_CODE)
    for text in (sol.AGENT_SOLUTION, sol.EVALS_SOLUTION):
        assert "\n    raise NotImplementedError\n" not in text
        compile(text, "solution", "exec")


def test_index_is_module_33s_and_the_tools_follow_the_contract():
    """docs/AUTHORING.md, "Agent modules (37-39)": index.py is module 33's, the tools exactly so."""
    assert (MODULE / "starter/index.py").read_text() == (ROOT / "modules/llm-rag/starter/index.py").read_text()
    tree = ast.parse(sol.AGENT_STARTER)
    defs = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign)
            and isinstance(n.targets[0], ast.Name)}
    search = ast.literal_eval(defs["SEARCH_TOOL"])
    read = ast.literal_eval(defs["READ_TOOL"])
    assert search["function"]["name"] == "search_lessons"
    assert search["function"]["description"] == ("Search the course lessons. Returns the k chunks "
                                                 "closest in meaning to the query, best first.")
    assert search["function"]["parameters"]["required"] == ["query"]
    assert read["function"]["description"] == "The whole text of one lesson, by its slug (e.g. git-undo)."
    assert "seed" not in sol.AGENT_STARTER


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    assert "LLM_API_KEY=course-test-key" in (MODULE / "starter/.env.example").read_text()


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name


def test_lesson_links_no_module_built_alongside():
    """Modules 35 to 39 are built side by side: the lesson never links them."""
    for slug in ("llm-retrieval-tuning", "llm-judges", "llm-mcp", "llm-agent-frameworks"):
        assert f"]({slug}" not in LESSON and f"/{slug}/" not in LESSON and f"../{slug}" not in LESSON, slug
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_script_scripts_every_task_with_three_variants():
    script = load_script(SCRIPT)
    tasks = [json.loads(line) for line in (ROOT / "data/agent-tasks.jsonl").read_text().splitlines()]
    for case in tasks:
        mine = [r for r in script["rules"] if r["name"].startswith(case["id"] + "-")]
        assert any(r["name"] == f"{case['id']}-plan" for r in mine), case["id"]
        for rule in mine:
            if "variants" in rule["reply"]:
                assert len(rule["reply"]["variants"]) == 3, rule["name"]
    for rule in script["rules"]:
        assert "seed" not in json.dumps(rule.get("when", {})), rule["name"]


def test_fake_llm_banner_in_the_lesson():
    r = subprocess.Popen([sys.executable, "-m", "course", "fake-llm", SLUG, "--port", "0"], cwd=ROOT,
                         stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    try:
        lines = []
        for line in r.stdout:
            lines.append(line)
            if line.startswith("Ready:"):
                break
    finally:
        r.terminate()
        r.wait(timeout=10)
    port = re.search(r":(\d+)/v1", lines[-1]).group(1)
    banner = "".join(lines).replace(f":{port}", ":8100")
    assert "\n".join("   " + line if line.strip() else line for line in banner.splitlines()) in LESSON


def test_lesson_pure_examples():
    """The examples that need no model: pass^k and pass@k, and the τ-bench formula."""
    import math
    assert f"{math.comb(2, 2) / math.comb(3, 2):.2f}" == "0.33"
    g = {"math": math}
    exec(compile(sol.EVALS_CODE["pass_hat_k"] + sol.EVALS_CODE["pass_at_k"], "e", "exec"), g)  # noqa: S102
    records = ([{"id": "t01", "passed": True}] * 3
               + [{"id": "t02", "passed": p} for p in (False, True, False)])
    assert [round(g["pass_hat_k"](records, k), 2) for k in (1, 2, 3)] == [0.67, 0.5, 0.5]
    assert [round(g["pass_at_k"](records, k), 2) for k in (1, 2, 3)] == [0.67, 0.83, 1.0]
    for text in ("0.67", "0.83"):
        assert text in LESSON


# The lesson's examples, computed in one process in a learner's work folder with the fake model,
# then looked for in the lesson. Every vector comes from the warmed cache.
EXAMPLES = r'''
import contextlib, io, json, sys
sys.path.insert(0, "work/llm-agents")
import index
from course.embeddings import embed_cached
index.embed = lambda texts: embed_cached(list(texts))
import agent, evals
from agent import *

out = {}
def shown(fn, *args, **kwargs):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        fn(*args, **kwargs)
    return buffer.getvalue()

tasks = evals.load_tasks()
by_id = {case["id"]: case for case in tasks}
out["search"] = repr([(c["id"], c["score"]) for c in search_lessons("How do I undo my last commit?", k=2)])
out["read_missing"] = repr(read_lesson("gti-undo"))
plan = make_plan(by_id["t02"]["task"])
out["plan"] = repr(plan)
out["numbered"] = numbered(plan)
out["first"] = repr(first_messages("How do I stash?", ["Search the lessons.", "Answer."]))
out["run_tool"] = repr([c["id"] for c in run_tool("search_lessons", {"query": "stash", "k": 2})])
out["run_tool_bad"] = repr(run_tool("search_lessons", {"q": "stash"}))
out["run_tool_web"] = repr(run_tool("web_search", {"query": "stash"}))
out["agent_t02"] = shown(agent.main, by_id["t02"]["task"])
state = run_agent(by_id["t10"]["task"])
out["t10_lessons"] = repr(state["lessons"])
out["t10_calls"] = repr(state["model_calls"])
out["trace_t10"] = shown(show_trace, state)
for n in range(3):
    state = run_agent(by_id["t11"]["task"])
out["trace_t11_3"] = shown(show_trace, state)
for n in range(3):
    state = run_agent(by_id["t11"]["task"], report=True)
out["t11_report"] = repr((state["status"], state["answer"]))
state = {"answer": "Run `git reflog` (git-undo).", "tools_used": ["search_lessons"], "lessons": ["git-undo", "git-commits"]}
out["outcome"] = repr((evals.outcome_ok(by_id["t01"], state), evals.right_tools_ok(by_id["t01"], state)))
out["report"] = shown(evals.main, [])
print(json.dumps(out))
'''


def run_examples(learner):
    start(learner, SLUG)
    sol.solve(learner)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(ROOT / "src"), "HF_HUB_OFFLINE": "1"}
        env.pop("COURSE_EMBEDDINGS_CACHE", None)
        r = subprocess.run([sys.executable, "-c", EXAMPLES], cwd=learner, env=env,
                           capture_output=True, text=True, timeout=600)
        used = {req["rule"] for req in server.model_requests}
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1]), used


def test_lesson_examples_are_what_the_agent_gives(warm, learner):
    out, used = run_examples(learner)
    names = {rule["name"] for rule in load_script(SCRIPT)["rules"]}
    # The plan and turn rules of every task, and the last-step report (the "-text" rules are
    # for an agent with no final_answer tool yet: Tasks 2 and 3, which the checks run).
    wanted = {n for n in names if not n.endswith("-text") and not n.startswith("other-")}
    assert wanted <= used, wanted - used
    assert "default" not in used
    for key in ("plan", "first", "run_tool", "run_tool_bad", "run_tool_web", "t10_lessons", "t10_calls",
                "t11_report", "outcome", "read_missing"):
        assert f"\n{out[key]}\n" in LESSON, (key, out[key])
    assert f"\n{out['numbered']}\n" in LESSON, out["numbered"]
    assert out["agent_t02"] in LESSON, out["agent_t02"]
    assert out["trace_t10"] in LESSON, out["trace_t10"]
    assert out["trace_t11_3"] in LESSON, out["trace_t11_3"]
    assert f"$ uv run python work/llm-agents/evals.py\n{out['report']}```" in LESSON, out["report"]
    scores = dict(ast.literal_eval(out["search"]))
    assert list(scores) == ["git-undo#8", "git-undo#9"]


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner, capture_output=True, text=True)
        assert r.returncode == 0, path
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.env.example" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in f"\n{tracked}"
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_reference_solution_passes_every_task(warm, learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Add a step budget and a final report" in r.stdout
    assert "Task 8 (optional): Measure pass^k" in r.stdout


def test_optional_tasks_do_not_block_completion(warm, learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "no `report` parameter yet" in r.stdout, r.stdout
    assert "· Task 8 (optional): Measure pass^k" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(warm, learner):
    """The lesson builds the agent up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    for n in range(1, 6):
        agent, evals = sol.upto(n)
        sol.write(learner, agent, evals)
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {TASK_TITLES[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {TASK_TITLES[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-agents/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_6(warm, learner):
    start(learner, SLUG)
    agent, evals = sol.upto(5)
    sol.write(learner, agent, evals)
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


A = sol.AGENT_CODE
E = sol.EVALS_CODE
R4 = sol.RUN_AGENT[4]


def agent_with(task, **changes):
    return {**sol.agent_parts(task), **changes}


# Each entry: (agent.py's parts, evals.py's parts (None: none written), message(s) that must show).
MISTAKES = {
    # Task 1
    "numbered_from_0": (agent_with(1, numbered=swap(A["numbered"], ", start=1", "")), None,
                        ("counted from 0",)),
    "no_plan_format": (agent_with(1, make_plan=swap(A["make_plan"], ", response_format=PLAN_FORMAT", "")),
                       None, ("didn't send PLAN_FORMAT",)),
    "no_fallback": (agent_with(1, make_plan=swap(swap(swap(A["make_plan"], "    try:\n        return json", "    return json"),
                                                      "    except (ValueError, TypeError, KeyError):\n", ""),
                                                 "        return list(FALLBACK_PLAN)\n", "")),
                    None, ("Models don't always send what you asked for",)),
    "fallback_itself": (agent_with(1, make_plan=swap(A["make_plan"], "list(FALLBACK_PLAN)", "FALLBACK_PLAN")),
                        None, ("Give back a copy",)),
    # Task 2
    "plan_in_system": (agent_with(2, first_messages='''def first_messages(task, plan):
    return [{"role": "system", "content": AGENT_SYSTEM + "\\n\\nYour plan:\\n" + numbered(plan)},
            {"role": "user", "content": task}]
'''), None, ("put the plan in the system prompt",)),
    "task_and_plan_together": (agent_with(2, first_messages='''def first_messages(task, plan):
    return [{"role": "system", "content": AGENT_SYSTEM},
            {"role": "user", "content": task + "\\n\\nYour plan:\\n" + numbered(plan)}]
'''), None, ("gave back two messages",)),
    "no_assistant_message": (agent_with(2, run_agent=swap(sol.RUN_AGENT[2], "        messages.append(message)\n", "")),
                             None, ("The fake model refused the conversation",)),
    "first_call_only": (agent_with(2, run_agent=swap(sol.RUN_AGENT[2], '''        for call in message["tool_calls"]:
            result = run_tool(call["function"]["name"], arguments_of(call))
            messages.append(tool_message(call, result))''', '''        call = message["tool_calls"][0]
        result = run_tool(call["function"]["name"], arguments_of(call))
        messages.append(tool_message(call, result))''')), None, ("The fake model refused the conversation",)),
    "max_steps_constant": (agent_with(2, run_agent=swap(sol.RUN_AGENT[2], "range(max_steps)", "range(MAX_STEPS)")),
                           None, ("Use the parameter max_steps",)),
    "run_tool_crashes": (agent_with(2, run_tool='''def run_tool(name, arguments):
    return FUNCTIONS[name](**arguments)
'''), None, ("A failed tool call goes back to the model",)),
    # Task 3
    "calls_from_0": (agent_with(3, new_state=swap(A["new_state"], '"model_calls": 1', '"model_calls": 0')),
                     None, ("starts \"model_calls\" at 0",)),
    "lessons_from_read": (agent_with(3, record_step=swap(A["record_step"], '''    if name == "search_lessons" and isinstance(result, list):''',
                                                        '''    if name == "read_lesson":
        state["lessons"].append(arguments["lesson"])
    if name == "search_lessons" and isinstance(result, list):''')), None, ("SEARCHES found",)),
    "no_notes": (agent_with(3, run_agent=swap(sol.RUN_AGENT[3], '''        if message.get("content"):
            state["notes"].append(message["content"])
''', "")), None, ("thinking out loud",)),
    "repeated_lessons": (agent_with(3, record_step=swap(A["record_step"], '''            if chunk["lesson"] not in state["lessons"]:
                state["lessons"].append(chunk["lesson"])''', '''            state["lessons"].append(chunk["lesson"])''')), None, ("lists git-undo twice",)),
    # Task 4
    "runs_repeats": (agent_with(4, run_agent=swap(R4, "            if is_repeat(state, name, arguments):", "            if False:")),
                     None, ("ran it 6 times",)),
    "no_gave_up": (agent_with(4, run_agent=swap(R4, '    state["status"] = "gave_up"\n', "")), None,
                   ("\"status\" \"gave_up\"",)),
    "no_final_tool_sent": (agent_with(4, run_agent=R4.replace("TOOLS + [FINAL_ANSWER_TOOL]", "TOOLS")),
                           None, ("Send TOOLS + [FINAL_ANSWER_TOOL]",)),
    "repeat_last_only": (agent_with(4, is_repeat='''def is_repeat(state, name, arguments):
    if not state["steps"]:
        return False
    last = state["steps"][-1]
    return last["tool"] == name and last["arguments"] == arguments
'''), None, ("not just the last",)),
    "text_answer_not_counted": (agent_with(4, run_agent=swap(swap(R4, '''        state["model_calls"] += 1
        calls = message.get("tool_calls") or []
''', '''        calls = message.get("tool_calls") or []
'''), '''            return state
        if message.get("content"):''', '''            return state
        state["model_calls"] += 1
        if message.get("content"):''')), None, ("the call that answers counts too",)),
    "repeat_text_compare": (agent_with(4, is_repeat=swap(A["is_repeat"], 'step["arguments"] == arguments',
                                                         'json.dumps(step["arguments"]) == json.dumps(arguments)')),
                            None, ("in another order",)),
    # Task 5
    "outcome_any": (agent_with(4), dict(sol.evals_parts(5), outcome_ok=swap(E["outcome_ok"], "all(", "any(")),
                    ("all(...), not any(...)",)),
    "outcome_none": (agent_with(4), dict(sol.evals_parts(5), outcome_ok=swap(E["outcome_ok"], '(state["answer"] or "")', 'state["answer"]')),
                     ("(state[\"answer\"] or \"\")",)),
    "runs_interleaved": (agent_with(4), dict(sol.evals_parts(5), run_eval=swap(
                         E["run_eval"], "    for case in cases:\n        for run in range(1, runs + 1):",
                         "    for run in range(1, runs + 1):\n        for case in cases:")),
                         ("each task's 3 runs in a row",)),
    "passed_or": (agent_with(4), dict(sol.evals_parts(5), run_eval=swap(E["run_eval"], "outcome and right_tools", "outcome or right_tools")),
                  ("BOTH checks pass",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(warm, learner, name):
    agent, evals, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, agent, evals or {})
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "warns_every_step": (dict(agent_with(7), run_agent=swap(sol.RUN_AGENT[7], "last = report and step == max_steps - 1",
                                                            "last = report")), "only before the LAST allowed call"),
    "status_done": (dict(agent_with(7), run_agent=sol.RUN_AGENT[7].replace('"partial" if last else "done"', '"done"')),
                    "a partial report"),
    "pass_hat_biased": (None, "overestimates"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(warm, learner, name):
    agent, message = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    evals = sol.evals_parts(8)
    if name == "pass_hat_biased":
        evals["pass_hat_k"] = swap(E["pass_hat_k"], "math.comb(c, k) / math.comb(n, k)", "(c / n) ** k")
    sol.write(learner, agent, evals)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "(optional)" in r.stdout and message in r.stdout, r.stdout


# Task 6: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-agents/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([dict(c, model="course-model") for c in sol.LIVE_CALLS], {}, "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", message_count=2, status=429)] * 3, {}, "429 is a free-tier rate limit"),
    "no_plans": ([c for c in sol.LIVE_CALLS if c["message_count"] != 2] * 2, {}, "plan call(s)"),
    "no_tools": ([sol.LIVE_CALLS[0], call("Run git reflog.", message_count=3)] * 2, {}, "never called search_lessons"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(warm, learner, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    agent, evals = sol.upto(5)
    sol.write(learner, agent, evals)
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_a_long_thought_that_hides_the_tool_call_still_passes_task_6(warm, learner):
    """A preview is 300 characters: a wordy thought can push the call off its end."""
    start(learner, SLUG)
    agent, evals = sol.upto(5)
    sol.write(learner, agent, evals)
    thought = "I'll look through the lessons for this. " * 10
    calls = [dict(c, reply_preview=thought[:300]) if c["message_count"] >= 3 else c
             for c in sol.LIVE_CALLS]
    sol.write_live_run(learner, calls)
    r = check(learner)
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/evals.py", "--live"]
    assert entry["requires"] == ["llm-judges"] and entry.get("needs_models") is True
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON
