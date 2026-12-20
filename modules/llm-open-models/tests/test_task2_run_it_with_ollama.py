"""Run it with Ollama"""

import re

import yaml
from _checks import (
    COMPOSE, GITIGNORE, IMAGE, OLLAMA, Q4, SLUG, TASK2, explain_crash, get_function, ignored_by,
    model, run_with,
    script, solution, tracked, work_path,
)

from course.testing import fail

HELLO_RULE = "hello-q4"


def load_compose():
    work = work_path()
    path = work / "compose.yaml"
    others = [n for n in ("compose.yml", "docker-compose.yml", "docker-compose.yaml")
              if (work / n).exists()]
    if not path.exists():
        if others:
            fail(f"I found {others[0]} in work/{SLUG}/. This module's file is called compose.yaml: "
                 "rename it.", see=COMPOSE)
        fail(f"I can't find work/{SLUG}/compose.yaml. Did you run `uv run course start {SLUG}`? "
             "If you deleted it, make it again and write the ollama service in it.", see=COMPOSE)
    text = path.read_text()
    if "\t" in text:
        line = text[:text.index("\t")].count("\n") + 1
        fail(f"compose.yaml has a tab on line {line}. YAML only allows spaces for indenting: "
             "replace it with spaces (2 per level).", see=COMPOSE)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1})" if mark else ""
        fail(f"compose.yaml isn't valid YAML{where}: {getattr(exc, 'problem', None) or exc}. "
             "Check the indenting: 2 spaces per level, and a space after each colon.", see=COMPOSE)
    if not data:
        fail("compose.yaml has no services yet (it's only comments). Task 2: write the ollama "
             "service, with its image, port and volume.", see=COMPOSE)
    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
        fail("compose.yaml should start with services: at the left edge, with the ollama service "
             "indented under it.", see=COMPOSE)
    return data


def test_compose_file():
    """compose.yaml runs Ollama: the pinned image, port 11434 and a named volume for models"""
    data = load_compose()
    services = data["services"]
    if "ollama" not in services:
        names = ", ".join(map(str, services)) or "none"
        fail(f"compose.yaml has no service called ollama (it has: {names}). Name it exactly "
             "ollama: the lesson's commands (docker compose exec ollama ...) use that name.",
             see=COMPOSE)
    ollama = services["ollama"]
    if not isinstance(ollama, dict):
        fail("The ollama service has nothing under it. Its settings (image:, ports:, volumes:) go "
             "on the lines under ollama:, indented 2 spaces more.", see=COMPOSE)
    image = str(ollama.get("image") or "").strip()
    if not image:
        fail(f"The ollama service has no image:. Write image: {IMAGE}.", see=COMPOSE)
    # docker.io/ollama/ollama:0.40.24 is the same image, written in full
    short = image.removeprefix("docker.io/").removeprefix("library/")
    if short in ("ollama/ollama", "ollama/ollama:latest"):
        fail(f"The ollama service runs {image}, which means whatever version is newest on the day "
             f"you pull it, so it can change under you. Pin the version: image: {IMAGE}.",
             see=COMPOSE)
    if short != IMAGE:
        fail(f"The ollama service runs {image}. This module pins {IMAGE}: write image: {IMAGE}.",
             see=COMPOSE)
    ports = ollama.get("ports") or []
    if not isinstance(ports, list):
        fail("ports: takes a list: a line `- \"127.0.0.1:11434:11434\"` under it.", see=COMPOSE)

    def publishes(port):
        if isinstance(port, dict):
            return str(port.get("target")) == "11434" and str(port.get("published")) == "11434"
        parts = str(port).split(":")
        return len(parts) >= 2 and parts[-1].split("/")[0] == "11434" and parts[-2] == "11434"

    if not any(publishes(p) for p in ports):
        shown = ", ".join(map(str, ports)) or "none"
        fail(f"The ollama service publishes {shown}, but it should publish Ollama's port, 11434, "
             "on the same port of your computer, at 127.0.0.1 only: "
             "`- \"127.0.0.1:11434:11434\"` under ports:. (In quotes: YAML reads some unquoted "
             "xx:yy as a number.)", see=COMPOSE)
    volumes = ollama.get("volumes") or []
    mounts = []
    for v in volumes if isinstance(volumes, list) else []:
        if isinstance(v, dict):
            mounts.append((str(v.get("source") or ""), str(v.get("target") or "")))
        else:
            parts = str(v).split(":")
            if len(parts) >= 2:
                mounts.append((parts[0], parts[1]))
    target = [source for source, where in mounts if where.rstrip("/") == "/root/.ollama"]
    if not target:
        fail("The ollama service keeps no volume at /root/.ollama, where Ollama stores the models "
             "it pulls, so they'd be lost each time the container is made again. Add "
             "`- ollama-models:/root/.ollama` under volumes:.", see=COMPOSE)
    source = target[0]
    if source.startswith((".", "/", "~")):
        fail(f"The ollama service mounts {source}, a folder on your computer, at /root/.ollama. "
             "Use a named volume instead (`- ollama-models:/root/.ollama`), so hundreds of MB of "
             "model files stay out of your course folder, and out of Git.", see=COMPOSE)
    declared = data.get("volumes") or {}
    if not isinstance(declared, dict) or source not in declared:
        fail(f"The ollama service uses the volume {source}, but compose.yaml doesn't declare it, "
             "and Compose stops with \"refers to undefined volume\". Add, at the left edge:\n"
             f"volumes:\n  {source}:", see=COMPOSE)
    if not tracked(f"work/{SLUG}/compose.yaml"):
        fail(f"work/{SLUG}/compose.yaml isn't committed. Commit it: git add work/{SLUG} && git "
             "commit -m \"llm-open-models: Ollama in Compose\".", see=TASK2)


def test_gitignore_keeps_model_files_out():
    """your work/llm-open-models/.gitignore keeps model files out of Git, and nothing else"""
    rel = f"work/{SLUG}/.gitignore"
    path = work_path() / ".gitignore"
    if not path.exists():
        fail(f"There's no {rel}. Make it, with lines that keep model files out of Git: *.gguf, "
             "*.safetensors, *.bin, models/ and .ollama/.", see=GITIGNORE)
    for sample, what in [(f"work/{SLUG}/smollm2-360m-q4_k_m.gguf", "*.gguf"),
                         (f"work/{SLUG}/model.safetensors", "*.safetensors"),
                         (f"work/{SLUG}/pytorch_model.bin", "*.bin"),
                         (f"work/{SLUG}/models/notes.txt", "models/"),
                         (f"work/{SLUG}/.ollama/models/blobs/sha256-4ca416", ".ollama/")]:
        source = ignored_by(sample)
        if source != rel:
            also = (f" (the course folder's own {source} ignores it, but this module's file should "
                    "say so too: your work is copied to projects that don't have the course's "
                    ".gitignore)" if source else "")
            fail(f"Your {rel} doesn't ignore {sample.split('/', 2)[2]}{also}. Add the line {what}.",
                 see=GITIGNORE)
    for keep in (f"work/{SLUG}/golocal.py", f"work/{SLUG}/compose.yaml",
                 f"work/{SLUG}/results.json", f"work/{SLUG}/live_run.json",
                 f"work/{SLUG}/hub_models.json"):
        if ignored_by(keep):
            fail(f"Your {rel} also ignores {keep.split('/', 2)[2]}, which you commit: the script, "
                 "its config and its results stay in Git. Make the rules match model files only.",
                 see=GITIGNORE)
    if not tracked(rel):
        fail(f"{rel} isn't committed. Commit it: git add {rel} && git commit -m "
             "\"llm-open-models: keep model files out of Git\".", see=TASK2)


def test_hello_on_the_fake():
    """hello() sends one message to /chat/completions, with a key, and gives back the reply"""
    s = solution()
    hello = get_function(s, "hello")
    want = next(r for r in script()["rules"] if r["name"] == HELLO_RULE)["reply"]["text"]
    with model(api_key=None) as (llm, client):
        run = run_with(llm, f"hello(base_url, \"{Q4}\")", hello, llm.base_url, Q4, explain=False)
        if not run.requests:
            if run.error is not None:
                explain_crash(run)
            fail("hello() didn't send a request. Use httpx.post(...) to the base URL plus "
                 "/chat/completions.", see=OLLAMA)
        sent = run.requests[-1]
        if sent["path"] != "/v1/chat/completions":
            fail(f"hello() sent its request to {sent['path']}, but chat goes to the base URL plus "
                 "/chat/completions: base_url.rstrip(\"/\") + \"/chat/completions\".", see=OLLAMA)
        if not sent["auth_ok"]:
            fail("hello() sent no key. Ollama ignores it, but OpenAI-compatible APIs (and the "
                 "fake) need one that isn't empty: headers={\"Authorization\": \"Bearer ollama\"}.",
                 see=OLLAMA)
        if run.error is not None:
            explain_crash(run)
        body = sent["body"] or {}
        if body.get("model") != Q4:
            fail(f"hello() asked for the model {body.get('model')!r}, but it should send the model "
                 f"it was given, as it is: {Q4!r}, the full tag.", see=OLLAMA)
        users = [m for m in body.get("messages") or [] if m.get("role") == "user"]
        if not users or users[-1].get("content") != s.HELLO:
            fail("hello() should send one user message whose content is HELLO.", see=TASK2)
        if run.value != want:
            fail(f"hello() gave back {str(run.value)[:200]!r}, but the fake answered {want!r}. "
                 "Give back the reply's text: response.json()[\"choices\"][0][\"message\"]"
                 "[\"content\"].", see=OLLAMA)
        run = run_with(llm, "hello(base_url + \"/\", ...)", hello, llm.base_url + "/", Q4,
                       explain=False)
        path = run.requests[-1]["path"] if run.requests else ""
        if re.search(r"//", path) or run.value != want:
            fail("hello() with a base URL that ends in / (Gemini's docs write theirs that way) "
                 f"sent its request to {path}. Join them cleanly: base_url.rstrip(\"/\") + "
                 "\"/chat/completions\".", see=OLLAMA)
