"""The gate in CI"""

import re

from _checks import CI_SECTION, SLUG, TASK10, committed, committed_text

from course.testing import expect, fail

WORKFLOW_FILE = ".github/workflows/assistant-ci.yml"
FAKE_PORT = 8100
FAKE_ENV = {"LLM_API_KEY": "course-test-key", "LLM_MODEL": "course-model",
            "LLM_EMBED_MODEL": "course-embed"}


def read_workflow():
    import yaml

    text = committed_text(WORKFLOW_FILE, "Write it at the top of the course folder, in "
                          ".github/workflows/ next to check.yml, as the lesson shows, then commit "
                          "it.", TASK10)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as err:
        where = getattr(err, "problem_mark", None)
        line = f" near line {where.line + 1}" if where else ""
        fail(f"{WORKFLOW_FILE} isn't valid YAML{line}: {getattr(err, 'problem', err)}. Check the "
             "indentation: two spaces per level, and `- ` before each step.", see=CI_SECTION)
    if not isinstance(data, dict):
        fail(f"{WORKFLOW_FILE} should be a workflow: name, on and jobs.", see=CI_SECTION)
    return text, data


def steps_of(data):
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        fail(f"{WORKFLOW_FILE} has no jobs. Under `jobs:`, add one job (like `gate:`) with "
             "`runs-on: ubuntu-latest` and its `steps:`.", see=CI_SECTION)
    if len(jobs) != 1:
        fail(f"{WORKFLOW_FILE} has {len(jobs)} jobs. Keep one: each job runs on its own machine, "
             "so a fake model started in one job can't answer another.", see=CI_SECTION)
    job = next(iter(jobs.values()))
    steps = job.get("steps") if isinstance(job, dict) else None
    if not isinstance(steps, list) or not all(isinstance(step, dict) for step in steps):
        fail(f"The job in {WORKFLOW_FILE} has no list of steps. Each step starts with `- ` under "
             "`steps:`.", see=CI_SECTION)
    return job, steps


def run_lines(step):
    text = str(step.get("run") or "").replace("\\\n", " ")
    lines = (re.sub(r"(^|\s)#.*$", "", line).strip() for line in text.splitlines())
    return [line for line in lines if line]


def find(steps, test):
    return next(((i, 0) for i, step in enumerate(steps) if test(step)), None)


def find_line(steps, *words):
    for i, step in enumerate(steps):
        for j, line in enumerate(run_lines(step)):
            if all(word in line for word in words):
                return i, j
    return None


def truthy(value):
    return value not in (None, False, "false", "False", 0, "")


def test_workflow_is_committed_under_its_name():
    """.github/workflows/assistant-ci.yml is committed"""
    read_workflow()
    expect(committed(f"work/{SLUG}/baseline.json"),
           f"work/{SLUG}/baseline.json isn't committed: the gate in CI compares with it (Task 9).",
           see=TASK10)


def test_workflow_runs_the_gate():
    """the workflow installs PyTorch and the embedding model, starts the fake model and runs the gate"""
    _, data = read_workflow()
    on = data.get("on", data.get(True))  # YAML 1.1 reads a bare `on` as True
    pushed = on == "push" or (isinstance(on, (list, dict)) and "push" in on)
    expect(pushed, f"{WORKFLOW_FILE} doesn't run on push. Start it with `on:` and, under it, "
           "`push:` and `pull_request:`.", see=CI_SECTION)
    job, steps = steps_of(data)
    checkout = find(steps, lambda st: str(st.get("uses", "")).startswith("actions/checkout@"))
    expect(checkout is not None, "The job never checks out your code. Its first step: "
           "`- uses: actions/checkout@v7`.", see=CI_SECTION)
    setup = find(steps, lambda st: str(st.get("uses", "")).startswith("astral-sh/setup-uv@"))
    expect(setup is not None, "The job never installs uv. Add `- uses: astral-sh/setup-uv@v7`, "
           "with `python-version: \"3.12\"`.", see=CI_SECTION)
    install = find_line(steps, "uv sync")
    expect(install is not None, "The job never installs the course's packages: add a step that "
           "runs `uv sync --frozen --group retrieval`.", see=CI_SECTION)
    expect(find_line(steps, "uv sync", "--group", "retrieval") is not None,
           "The job runs `uv sync` without `--group retrieval`. The fake model embeds with a real "
           "embedding model, which needs PyTorch: `uv sync --frozen --group retrieval`.",
           see=CI_SECTION)
    models = find_line(steps, "course models")
    expect(models is not None,
           f"The job never downloads the embedding model. Add a step that runs "
           f"`uv run --no-sync course models {SLUG}` (an actions/cache step before it saves the "
           "download for next time).", see=CI_SECTION)
    start = find_line(steps, "fake-llm", SLUG, "--background")
    if start is None and find_line(steps, "fake-llm", SLUG) is not None:
        fail("The job starts the fake model without --background, so that step would wait "
             f"forever. Run `uv run --no-sync course fake-llm {SLUG} --background`.",
             see=CI_SECTION)
    expect(start is not None, f"The job never starts this module's fake model. Add a step that "
           f"runs `uv run --no-sync course fake-llm {SLUG} --background` before the gate.",
           see=CI_SECTION)
    gate_at = find_line(steps, f"work/{SLUG}/gate.py")
    expect(gate_at is not None, f"The job never runs the gate. Add a step that runs "
           f"`uv run --no-sync python work/{SLUG}/gate.py`.", see=CI_SECTION)
    expect(checkout < setup < install < models < start < gate_at,
           "The job's steps are in the wrong order. They run top to bottom: check out, set up "
           "uv, install (with the retrieval group), download the model, start the fake model, "
           "then the gate.", see=CI_SECTION)
    step = steps[gate_at[0]]
    line = run_lines(step)[gate_at[1]]
    after = line[line.index(f"work/{SLUG}/gate.py"):]
    for bad, why in (("--save", "overwrites the baseline, so it always passes. In CI, run plain "
                                "gate.py: it compares with the committed baseline."),
                     ("||", "runs the command after it whenever the gate fails, and the step "
                            "passes."),
                     ("|", "sends the output through a pipe: the step's exit code is then the "
                           "last command's, not the gate's.")):
        expect(bad not in after, f"The gate's line has `{bad}`, which {why} Run gate.py on its "
               "own: the step's exit code IS the gate.", see=CI_SECTION)
    expect(not any(re.search(r"\bexit\s+0\b", text) for text in run_lines(step)),
           "The gate's step runs `exit 0`, which says \"passed\" whatever the gate found.",
           see=CI_SECTION)
    expect(not truthy(step.get("continue-on-error")) and not truthy(job.get("continue-on-error")),
           "The workflow has `continue-on-error`, so a failed gate never fails the run. Remove it.",
           see=CI_SECTION)
    expect(step.get("if") in (None, "success()"),
           "The gate's step has an `if:`. Leave it out, so the gate runs on every push.",
           see=CI_SECTION)
    env = {}
    for scope in (data.get("env"), job.get("env"), step.get("env")):
        if isinstance(scope, dict):
            env.update(scope)
    url = str(env.get("LLM_BASE_URL", "")).rstrip("/")
    started = run_lines(steps[start[0]])[start[1]]
    port = re.search(r"--port[= ]+(\d+)", started)
    port = int(port.group(1)) if port else FAKE_PORT
    fakes = (f"http://127.0.0.1:{port}/v1", f"http://localhost:{port}/v1")
    expect(url in fakes,
           f"The gate's LLM_BASE_URL is {env.get('LLM_BASE_URL')!r}. In CI there's no .env (Git "
           "ignores it), so set the settings in the workflow's `env:`, pointing at the fake model "
           f"the job started: LLM_BASE_URL: {fakes[0]}.", see=CI_SECTION)
    wrong = {k: env.get(k) for k, v in FAKE_ENV.items() if env.get(k) != v}
    expect(not wrong,
           f"The workflow's env has {wrong}. Set LLM_API_KEY: course-test-key, LLM_MODEL: "
           "course-model and LLM_EMBED_MODEL: course-embed next to LLM_BASE_URL: the fake "
           "model's settings, which are no secret.", see=CI_SECTION)


def test_workflow_holds_no_secrets():
    """the workflow uses no secrets: the fake model needs none"""
    text, _ = read_workflow()
    expect("secrets." not in text,
           f"{WORKFLOW_FILE} reads a secret (`secrets.`). The gate runs on the fake model, which "
           "needs no real key: use LLM_API_KEY: course-test-key.", see=CI_SECTION)
