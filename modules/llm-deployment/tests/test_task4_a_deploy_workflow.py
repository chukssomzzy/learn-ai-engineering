"""A deploy workflow"""

import re

from _checks import (CICD, GH_SECRETS, HOOK, PINNING, SECRET_USE, SLUG, WORKFLOW, WORKFLOW_FILE,
                     find_step, job_env, read_workflow, run_lines, step_text, steps_of)

from course.testing import expect, expect_no_keys_committed, fail

ALLOWED_SECRETS = {"RENDER_DEPLOY_HOOK_URL", "ASSISTANT_API_KEY"}


def jobs():
    """(data, test job name, test job, deploy job name, deploy job)."""
    _, data = read_workflow()
    found = data.get("jobs")
    if not isinstance(found, dict) or not found:
        fail(f"{WORKFLOW_FILE} has no jobs. Under jobs:, write two: test and deploy.",
             see=WORKFLOW)
    def has(job, test):
        steps = job.get("steps") if isinstance(job, dict) else None
        return isinstance(steps, list) and any(isinstance(s, dict) and test(s) for s in steps)
    tests = [n for n, j in found.items() if has(j, lambda s: "fake-llm" in step_text(s))]
    deploys = [n for n, j in found.items()
               if has(j, lambda s: "RENDER_DEPLOY_HOOK_URL" in str(s.get("run", "")) + str(s.get("env", "")))]
    if not tests:
        fail(f"No job in {WORKFLOW_FILE} starts the fake model. The test job runs your service "
             f"on it: `uv run --no-sync course fake-llm {SLUG} --background`.", see=WORKFLOW)
    if not deploys:
        fail(f"No job in {WORKFLOW_FILE} calls Render's deploy hook. The deploy job POSTs to it: "
             "curl -fsS -X POST \"$RENDER_DEPLOY_HOOK_URL\", with RENDER_DEPLOY_HOOK_URL: "
             "${{ secrets.RENDER_DEPLOY_HOOK_URL }} in the step's env.", see=HOOK)
    test, deploy = tests[0], deploys[0]
    if test == deploy:
        fail(f"The job {test} both tests and deploys. Split it in two, test and deploy, with "
             "needs: test on the deploy job: then a failed test stops the deploy, and you can "
             "see which part failed.", see=CICD)
    return data, test, found[test], deploy, found[deploy]


def test_workflow_runs_on_push_to_main():
    """deploy.yml runs on a push to main"""
    _, data = read_workflow()
    on = data.get("on", data.get(True))  # YAML 1.1 reads a bare `on` as True
    push = on.get("push", "missing") if isinstance(on, dict) else ("push" if on == "push" or (
        isinstance(on, list) and "push" in on) else "missing")
    expect(push != "missing",
           f"{WORKFLOW_FILE} doesn't run on push. Start it with on: and, under it, push: with "
           "branches: [main].", see=WORKFLOW)
    branches = push.get("branches") if isinstance(push, dict) else None
    expect(branches is None or "main" in branches,
           f"{WORKFLOW_FILE} runs on pushes to {branches}, not main. Deploy what's on main: "
           "branches: [main].", see=WORKFLOW)


def test_test_job():
    """the test job builds the image and smoke-tests your service on the fake model"""
    data, name, job, _, _ = jobs()
    steps = steps_of(job, name)
    uses = [str(s.get("uses", "")) for s in steps]
    expect(any(u.startswith("actions/checkout@") for u in uses),
           f"The {name} job never checks out your code: add - uses: actions/checkout@v7 first.",
           see=WORKFLOW)
    expect(any(u.startswith("astral-sh/setup-uv@") for u in uses),
           f"The {name} job never installs uv: add - uses: astral-sh/setup-uv@v7, with "
           "python-version: \"3.12\".", see=WORKFLOW)
    sync = find_step(steps, lambda s: "uv sync" in step_text(s))
    expect(sync is not None,
           f"The {name} job never installs the course's packages: add a step that runs "
           "uv sync --frozen --group retrieval.", see=WORKFLOW)
    text = step_text(steps[sync])
    expect("retrieval" in text or "--all-groups" in text,
           f"The {name} job installs with `{run_lines(steps[sync])[0]}`, without the retrieval "
           "group. The fake model makes its vectors with a real embedding model, which needs it: "
           "uv sync --frozen --group retrieval.", see=WORKFLOW)
    fake = find_step(steps, lambda s: "fake-llm" in step_text(s))
    text = step_text(steps[fake])
    expect("--background" in text,
           "The test job starts the fake model without --background, so that step would wait "
           f"forever. Run uv run --no-sync course fake-llm {SLUG} --background.", see=WORKFLOW)
    expect(SLUG in text,
           f"The test job starts another module's fake model. Start this one: course fake-llm "
           f"{SLUG} --background.", see=WORKFLOW)
    build = find_step(steps, lambda s: re.search(r"docker (buildx )?build\b", step_text(s)))
    expect(build is not None,
           f"The {name} job never builds the image, so a broken Dockerfile would only show up on "
           f"Render. Add a step: docker build -t course-assistant work/{SLUG}", see=CICD)
    smoke = find_step(steps, lambda s: "smoke.py" in step_text(s))
    expect(smoke is not None,
           f"The {name} job never runs your smoke test. After starting the service, run uv run "
           f"--no-sync python work/{SLUG}/smoke.py http://127.0.0.1:8000", see=WORKFLOW)
    line = next(l for l in run_lines(steps[smoke]) if "smoke.py" in l)
    expect(re.search(r"https?://(127\.0\.0\.1|localhost)", line),
           f"The {name} job's smoke test runs `{line}`. It tests the service it started, on this "
           "machine: http://127.0.0.1:8000.", see=WORKFLOW)
    expect(fake < smoke and build < smoke,
           f"The {name} job's steps are in the wrong order: build the image and start the fake "
           "model before the smoke test.", see=WORKFLOW)
    db = find_step(steps, lambda s: re.search(r"docker compose\b.*\bup\b", step_text(s)))
    expect(db is not None or job.get("services"),
           f"The {name} job never starts the database, so the service has nothing to answer "
           "from. Add a step: docker compose up -d --wait db, with working-directory: "
           f"work/{SLUG}.", see=WORKFLOW)
    index = find_step(steps, lambda s: "index.py" in step_text(s))
    expect(index is not None and index < smoke,
           f"The {name} job never runs index.py before the smoke test, so the database has no "
           f"chunks and /ask can't cite any. Add a step: uv run --no-sync python work/{SLUG}/"
           "index.py, after the database and the fake model start.", see=WORKFLOW)
    serve = find_step(steps, lambda s: re.search(r"docker run\b|uvicorn", step_text(s)))
    expect(serve is not None and serve < smoke,
           f"The {name} job never starts the service before the smoke test, so smoke.py has "
           "nothing to call. Start it from the image you built: docker run -d --name api "
           "--network host -e PORT=8000 ... course-assistant (the lesson's step).", see=WORKFLOW)
    used = sorted(set(SECRET_USE.findall(str(job))))
    expect(not used,
           f"The {name} job uses secrets ({', '.join(used)}). It runs on the fake model, which "
           "needs none: keep secrets in the deploy job only.", see=GH_SECRETS)


def test_deploy_job():
    """the deploy job waits for the tests, calls the deploy hook, waits for this commit, and smoke-tests Render"""
    data, test_name, _, name, job = jobs()
    needs = job.get("needs")
    needs = [needs] if isinstance(needs, str) else needs or []
    expect(test_name in needs,
           f"The {name} job doesn't wait for {test_name}: jobs run at the same time unless told. "
           f"Add needs: {test_name} to it, so a failed test stops the deploy.", see=CICD)
    steps = steps_of(job, name)
    hook = find_step(steps, lambda s: "RENDER_DEPLOY_HOOK_URL" in str(s.get("run", "")))
    hook = hook if hook is not None else find_step(
        steps, lambda s: "RENDER_DEPLOY_HOOK_URL" in str(s.get("env", "")))
    env = job_env(data, job, steps[hook])
    hook_text = " ".join(run_lines(steps[hook])) + " " + env.get("RENDER_DEPLOY_HOOK_URL", "")
    expect("secrets.RENDER_DEPLOY_HOOK_URL" in re.sub(r"\s", "", hook_text),
           "The deploy hook's URL must come from ${{ secrets.RENDER_DEPLOY_HOOK_URL }}: it's a "
           "secret (anyone with it can deploy your service).", see=HOOK)
    expect("curl" in hook_text and ("POST" in hook_text or "-d" in hook_text.split()),
           "The deploy hook step should POST to the hook: curl -fsS -X POST "
           "\"$RENDER_DEPLOY_HOOK_URL\".", see=HOOK)
    wait = find_step(steps, lambda s: "/health" in step_text(s) and re.search(
        r"github\.sha|GITHUB_SHA", step_text(s)))
    expect(wait is not None,
           f"The {name} job never waits for Render to serve this commit. After the hook, poll "
           "$SERVICE_URL/health until its version is $GITHUB_SHA (the lesson's loop): a deploy "
           "takes minutes, and the smoke test must test the new code.", see=WORKFLOW)
    smoke = find_step(steps, lambda s: "smoke.py" in step_text(s))
    expect(smoke is not None,
           f"The {name} job never runs your smoke test against Render. Add a step: uv run "
           f"--no-sync python work/{SLUG}/smoke.py \"$SERVICE_URL\"", see=WORKFLOW)
    expect(hook < wait < smoke,
           f"The {name} job's steps are in the wrong order: call the hook, then wait for the "
           "commit, then the smoke test.", see=WORKFLOW)
    uses = [str(s.get("uses", "")) for s in steps[:smoke]]
    expect(any(u.startswith("actions/checkout@") for u in uses)
           and find_step(steps[:smoke], lambda s: "uv sync" in step_text(s)) is not None,
           f"The {name} job runs smoke.py without your code or its packages: each job starts on a "
           "fresh machine. Check out (actions/checkout), set up uv, and run uv sync --frozen "
           "before it.", see=WORKFLOW)
    env = job_env(data, job, steps[smoke])
    key = re.sub(r"\s", "", env.get("ASSISTANT_API_KEY", ""))
    expect(key == "${{secrets.ASSISTANT_API_KEY}}",
           "The smoke test against Render needs the service's key: give its step env: with "
           "ASSISTANT_API_KEY: ${{ secrets.ASSISTANT_API_KEY }}.", see=GH_SECRETS)
    line = next(l for l in run_lines(steps[smoke]) if "smoke.py" in l)
    url = line.split("smoke.py", 1)[1].split()[0].strip("\"'") if line.split("smoke.py", 1)[1].split() else ""
    if url.startswith("$"):
        url = env.get(url.strip("${}"), url)
    if "vars." in url:
        return
    expect(url.startswith("https://") and ".onrender.com" in url and "<" not in url,
           f"The deploy job's smoke test tests {url or 'no address'}. Give it your service's "
           "address, from the Render dashboard: SERVICE_URL: https://<your service>.onrender.com "
           "in the job's env, with your service's real name.", see=WORKFLOW)


def test_secrets_and_pinned_actions():
    """secrets come only from ${{ secrets.X }}, and every action is pinned"""
    text, data = read_workflow()
    if re.search(r"api\.render\.com/deploy/srv-", text):
        fail(f"{WORKFLOW_FILE} has the deploy hook's URL written in it, and anyone who reads your "
             "repository could deploy your service. Regenerate the hook on Render (Settings, "
             "Deploy Hook), store the new one as the secret RENDER_DEPLOY_HOOK_URL, and use "
             "${{ secrets.RENDER_DEPLOY_HOOK_URL }}.", see=HOOK)
    for name in sorted(set(SECRET_USE.findall(text)) - ALLOWED_SECRETS):
        if name in ("LLM_API_KEY", "DATABASE_URL"):
            fail(f"{WORKFLOW_FILE} uses secrets.{name}. The service's own secrets live only in "
                 "Render's environment: the workflow never needs them. Delete it from the "
                 "workflow, and from GitHub's secrets.", see=GH_SECRETS)
    for job in (data.get("jobs") or {}).values():
        for step in (job or {}).get("steps") or []:
            uses = str(step.get("uses", "")) if isinstance(step, dict) else ""
            if not uses or uses.startswith(("./", "docker://")):
                continue
            ref = uses.partition("@")[2]
            if not ref:
                fail(f"`uses: {uses}` has no version. Pin it: {uses}@v7, or a full commit SHA.",
                     see=PINNING)
            if not (re.fullmatch(r"v\d+(\.\d+){0,2}", ref) or re.fullmatch(r"[0-9a-f]{40}", ref)):
                fail(f"`uses: {uses}` follows {ref}, which changes whenever its owner pushes. Pin "
                     "a release (@v7) or, safest, a full commit SHA.", see=PINNING)
    expect_no_keys_committed(paths=[".github"], see=GH_SECRETS)
