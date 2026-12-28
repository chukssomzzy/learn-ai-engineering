"""Package it"""

import json
import re
from urllib.parse import urlparse

from _checks import SERVING, SLUG, TASK12, committed_text, rel

from course.testing import expect, expect_no_keys_committed, fail, fake_model_names
from course.testing import corpus_chunk_ids

OPTIONAL = True

HEAVY = ("torch", "transformers", "sentence-transformers", "sentence_transformers", "peft")
NEEDED = ("fastapi", "uvicorn", "httpx", "python-dotenv", "pydantic", "opentelemetry-api")


def text_of(name, make):
    return committed_text(rel(name), make, TASK12)


def instructions(dockerfile):
    """The Dockerfile's instructions, (KEYWORD, rest), with continuation lines joined."""
    joined = re.sub(r"\\\n", " ", dockerfile)
    out = []
    for line in joined.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            word, _, rest = line.partition(" ")
            out.append((word.upper(), rest.strip()))
    return out


def test_dockerfile():
    """the Dockerfile builds a small image: slim Python, no PyTorch, a user that isn't root"""
    steps = instructions(text_of("Dockerfile", "Write it as the lesson shows, then commit it."))
    froms = [rest for word, rest in steps if word == "FROM"]
    expect(froms and re.match(r"python:3\.12(\.\d+)?-slim\b", froms[-1]),
           f"The Dockerfile's image starts FROM {froms[-1] if froms else '(nothing)'}. Use a "
           "slim, pinned Python: FROM python:3.12.16-slim.", see=TASK12)
    users = [rest for word, rest in steps if word == "USER"]
    expect(users and users[-1] not in ("root", "0"),
           "The Dockerfile never switches away from root. Make a user (RUN useradd ...) and add "
           "USER app before the CMD, so a bug in the app can't change the image's files.",
           see=TASK12)
    copied = " ".join(rest for word, rest in steps if word in ("COPY", "ADD"))
    for name in ("app.py", "pipeline.py", "assistant.py", "tools.py"):
        expect(name in copied or re.search(r"(^|\s)\.(\s|$)", copied),
               f"The Dockerfile never copies {name} into the image: the API imports it.",
               see=TASK12)
    expect(".env" not in copied, "The Dockerfile copies a .env into the image. Settings come "
           "from the environment at run time (compose.yaml's env_file), never baked in.",
           see=TASK12)
    run_cmd = " ".join(rest for word, rest in steps if word in ("CMD", "ENTRYPOINT"))
    expect("uvicorn" in run_cmd and "app:app" in run_cmd and "0.0.0.0" in run_cmd,
           "The Dockerfile's CMD should start uvicorn app:app --host 0.0.0.0 (on the PORT "
           "setting, 10000 by default): inside a container, 127.0.0.1 is unreachable from "
           "outside it.", see=TASK12)
    envs = " ".join(rest for word, rest in steps if word in ("ENV", "ARG"))
    expect(not re.search(r"\bROUTE[= ]+\"?1", envs),
           "The Dockerfile sets ROUTE=1, but the image has no router and no PyTorch: leave "
           "ROUTE unset.", see=TASK12)


def test_requirements_and_dockerignore():
    """requirements.txt pins the API's packages, without PyTorch; .dockerignore keeps out .env"""
    lines = [line.split("#")[0].strip().lower() for line in
             text_of("requirements.txt", "Write it as the lesson shows, then commit it.").splitlines()]
    names = {re.split(r"[=<>!~\[ ;]", line, maxsplit=1)[0] for line in lines if line}
    heavy = sorted(n for n in names if n in HEAVY)
    expect(not heavy, f"requirements.txt installs {', '.join(heavy)}. The API never routes in "
           "the container, so it needs no PyTorch: hundreds of MB the image doesn't need.",
           see=TASK12)
    missing = [n for n in NEEDED if n not in names]
    expect(not missing, f"requirements.txt has no {', '.join(missing)}: the API imports it.",
           see=TASK12)
    unpinned = [line for line in lines if line and "==" not in line]
    expect(not unpinned, f"requirements.txt doesn't pin {unpinned[:3]}: write each as "
           "name==version (the versions in uv.lock), so every build installs the same thing.",
           see=TASK12)
    ignored = [line.strip().rstrip("/") for line in
               text_of(".dockerignore", "Write it as the lesson shows, then commit it.").splitlines()]
    for name, why in ((".env", "your settings, with any real key"), ("router", "the router's "
                                                                     "90 MB of weights")):
        expect(name in ignored, f".dockerignore doesn't list {name}: it would send {why} into "
               "the build.", see=TASK12)


def test_compose():
    """compose.yaml runs the API on 127.0.0.1, with the real model's settings from the top .env"""
    import yaml

    data = yaml.safe_load(text_of("compose.yaml", "Write it as the lesson shows, then commit it."))
    services = data.get("services") if isinstance(data, dict) else None
    if not isinstance(services, dict) or not services:
        fail("compose.yaml has no services: write one, api, built from this folder (build: .).",
             see=TASK12)
    service = next((s for s in services.values() if isinstance(s, dict) and s.get("build")), None)
    if service is None:
        fail("No service in compose.yaml builds the image: add build: . to it.", see=TASK12)
    ports = [str(p) for p in service.get("ports") or []]
    expect(ports and all(p.startswith("127.0.0.1:") for p in ports),
           f"The service publishes {ports or 'no ports'}. Publish it on your computer only: "
           "\"127.0.0.1:8000:10000\".", see=TASK12)
    files = service.get("env_file") or []
    files = files if isinstance(files, list) else [files]
    top = [f for f in files if (f.get("path") if isinstance(f, dict) else f) == "../../.env"]
    expect(top and isinstance(top[0], dict) and top[0].get("required") is False,
           "The service should read the real model's settings from the .env at the top of the "
           "course folder, and still start without it: env_file: with - path: ../../.env and "
           "required: false.", see=TASK12)
    env = service.get("environment") or {}
    if isinstance(env, list):
        env = dict(item.split("=", 1) for item in env if "=" in item)
    base_url = str(env.get("LLM_BASE_URL", ""))
    expect(urlparse(base_url).hostname not in ("localhost", "127.0.0.1"),
           f"compose.yaml sets LLM_BASE_URL to {base_url}, but inside the container localhost "
           "is the container itself, not your computer: use http://host.docker.internal:11434/v1 "
           "for Ollama on your computer (with extra_hosts), as the lesson shows.", see=TASK12)
    expect(str(env.get("ROUTE", "0")) != "1",
           "compose.yaml sets ROUTE to 1, but the image has no router: set it to \"0\".",
           see=TASK12)
    expect("ASSISTANT_API_KEYS" in env, "The service has no ASSISTANT_API_KEYS: without it, "
           "every request gets a 401. Pass it from your .env: ASSISTANT_API_KEYS: "
           "${ASSISTANT_API_KEYS}.", see=TASK12)
    expect_no_keys_committed(see=TASK12)


def test_smoke_run():
    """smoke_run.json: the packaged API answered on localhost, with real citations"""
    make = (f"With `docker compose up -d` running, run `uv run python work/{SLUG}/smoke.py`, "
            "then commit the smoke_run.json it writes.")
    try:
        record = json.loads(text_of("smoke_run.json", make))
    except ValueError:
        record = None
    if not isinstance(record, dict) or not all(k in record for k in ("url", "health", "unauthenticated", "ask")):
        fail(f"The committed {rel('smoke_run.json')} isn't what smoke.py writes. {make}", see=TASK12)
    host = urlparse(str(record["url"])).hostname
    expect(host in ("127.0.0.1", "localhost"),
           f"smoke_run.json tested {record['url']}, but this task runs the image on your own "
           "computer: http://127.0.0.1:8000.", see=TASK12)
    expect(record["health"].get("status") == 200, "In smoke_run.json, GET /health didn't answer "
           f"200. {make}", see=TASK12)
    expect(record["unauthenticated"].get("status") == 401,
           f"In smoke_run.json, a question with no key answered "
           f"{record['unauthenticated'].get('status')}, not 401: the service has no key check.",
           see=SERVING)
    ask = record["ask"]
    expect(ask.get("status") == 200, f"In smoke_run.json, the question answered "
           f"{ask.get('status')}. Read the container's log: docker compose logs api.", see=TASK12)
    citations = ask.get("citations") or []
    real = corpus_chunk_ids()
    expect(citations and all(c in real for c in citations),
           f"In smoke_run.json the answer cites {citations}: it should cite real lesson chunks, "
           "like git-undo#8.", see=TASK12)
    model = str(ask.get("model") or "")
    expect(model and model not in fake_model_names() and not model.startswith("course-"),
           f"smoke_run.json was answered by {model or 'no model'}. The container can't reach the "
           "fake model on your computer, so it uses the real one from the .env at the top of the "
           "course folder.", see=TASK12)
