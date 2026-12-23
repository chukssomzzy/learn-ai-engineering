"""Deploy to Render"""

import re

from _checks import (BLUEPRINT, COMMIT, DIMENSIONS, ENV, GEMINI_URL, REAL_DIMENSIONS, RENDER, SECRET,
                     SECRETS, SLUG, TASK3, WORK, call_learner, env_vars, first_line, load,
                     render_service, settings_env)

from course.testing import expect, expect_env_not_tracked, expect_no_keys_committed, fail


def test_blueprint():
    """render.yaml describes a free web service, built from your Dockerfile, with a health check"""
    service = render_service()
    runtime = service.get("runtime") or service.get("env")
    expect(runtime == "docker",
           f"render.yaml's service has runtime: {runtime!r}. Write runtime: docker, so Render "
           "builds your Dockerfile.", see=BLUEPRINT)
    expect(service.get("plan") == "free",
           f"render.yaml's service has plan: {service.get('plan')!r}. Write plan: free. Without "
           "it, Render picks a paid instance for a new service.", see=RENDER)
    root = str(service.get("rootDir") or "").strip().strip("/").removeprefix("./")
    expect(root == WORK,
           f"render.yaml's service has rootDir: {service.get('rootDir')!r}. Your Dockerfile is in "
           f"{WORK}/, so write rootDir: {WORK} (Render builds there, and only changes there "
           "count).", see=BLUEPRINT)
    health = service.get("healthCheckPath")
    expect(health == "/health",
           f"render.yaml's service has healthCheckPath: {health!r}. Write healthCheckPath: "
           "/health, so Render sends traffic to a new deploy only once /health answers.",
           see=BLUEPRINT)
    trigger = service.get("autoDeployTrigger", "commit")
    if trigger is False or str(trigger).lower() == "off":
        return
    fail(f"render.yaml's autoDeployTrigger is {trigger!r}, so Render deploys every push itself, "
         "before your workflow's tests run. Write autoDeployTrigger: \"off\" (in quotes): your "
         "workflow deploys through the deploy hook, once the tests pass.", see=BLUEPRINT)


def test_blueprint_keeps_secrets_out():
    """render.yaml keeps the secrets out: sync: false and no value"""
    service = render_service()
    found = env_vars(service)
    for name in SECRETS:
        if name not in found:
            fail(f"render.yaml has no {name}. Add it with sync: false and no value: Render asks "
                 "you for it once, in its dashboard, and it never goes in Git.", see=SECRET)
        var = found[name]
        if "value" in var or "fromDatabase" in var:
            fail(f"render.yaml gives {name} a value, and render.yaml is committed: anyone who "
                 "reads your repository has it. Delete the value line and write sync: false. If "
                 "it was a real secret, change it at the provider now.", see=SECRET)
        if var.get("sync") is not False:
            fail(f"render.yaml's {name} has no sync: false, so Render never asks you for it. "
                 "Write sync: false under it.", see=SECRET)
    url = str(found.get("LLM_BASE_URL", {}).get("value", ""))
    expect(url.rstrip("/") == GEMINI_URL.rstrip("/"),
           f"render.yaml's LLM_BASE_URL is {url!r}. Render's servers can't reach a model on your "
           f"computer: use Gemini's, value: {GEMINI_URL}", see=RENDER)
    embed = str(found.get("LLM_EMBED_MODEL", {}).get("value", ""))
    expect(embed == "gemini-embedding-001",
           f"render.yaml's LLM_EMBED_MODEL is {embed!r}. Use value: gemini-embedding-001, the "
           "model you indexed Neon with: questions and chunks must be embedded the same way.",
           see=DIMENSIONS)
    size = str(found.get("LLM_EMBED_DIMENSIONS", {}).get("value", ""))
    expect(size == str(REAL_DIMENSIONS),
           f"render.yaml's LLM_EMBED_DIMENSIONS is {size!r}. It must be \"{REAL_DIMENSIONS}\", "
           "the size index.py --real gave the vectors in Neon (REAL_DIMENSIONS).", see=DIMENSIONS)
    for name in ("LLM_MODEL", "ASSISTANT_MIN_SCORE"):
        expect(name in found,
               f"render.yaml has no {name}. Add it: the service reads it at start.", see=RENDER)
    for name, var in found.items():
        value = str(var.get("value", ""))
        if re.search(r"postgres(ql)?://[^:\s]+:[^@\s]+@", value):
            fail(f"render.yaml's {name} holds a database URL with its password. Delete the value "
                 "and write sync: false. Then change the password on Neon: it's in your history.",
                 see=SECRET)
    expect_no_keys_committed(paths=[WORK], see=SECRET)


def test_health_reports_the_commit():
    """/health reports the commit Render deployed"""
    from fastapi.testclient import TestClient

    sha = "4f6c1e2d9b8a7c6d5e4f3a2b1c0d9e8f7a6b5c4d"

    def health(**env):
        with settings_env(None, **env):
            app = load("app.py")
            with TestClient(app.app) as client:
                return client.get("/health")

    for env, want, why in (({"RENDER_GIT_COMMIT": sha}, sha, "with RENDER_GIT_COMMIT set"),
                           ({}, "dev", "with neither variable set"),
                           ({"APP_VERSION": "1.2.3", "RENDER_GIT_COMMIT": sha}, "1.2.3",
                            "with APP_VERSION set too")):
        reply, err, _ = call_learner("GET /health", health, **env)
        if err:
            fail(f"GET /health crashed: {first_line(err)}", see=COMMIT)
        version = reply.json().get("version") if reply.status_code == 200 else None
        if want == sha and version == "dev":
            fail("With RENDER_GIT_COMMIT set (Render sets it to the deployed commit), /health "
                 "still says version \"dev\". In app.py's version(), use APP_VERSION if it's "
                 "set, else RENDER_GIT_COMMIT, else \"dev\".", see=COMMIT)
        expect(version == want,
               f"{why}, /health said version {version!r}, but it should be {want!r}. In app.py's "
               "version(): os.environ.get(\"APP_VERSION\") or os.environ.get(\"RENDER_GIT_COMMIT\")"
               " or \"dev\".", see=COMMIT)


def test_env_not_committed():
    """your .env files aren't committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=[f"work/{SLUG}"], see=TASK3)
