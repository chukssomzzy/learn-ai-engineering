"""Serve a quantised model with llama.cpp on the CPU"""

import posixpath
import re

import yaml
from _checks import (
    COMPOSE, FLAGS, GGUF, GGUF_SECTION, IMAGE, MODEL_URL, REPO, REVISION, SLOTS, SLOTS_SECTION,
    SLUG, TASK1, command_args, committed_text, flag_value, work_path,
)

from course.testing import fail

MIN_CTX_PER_SLOT = 512  # the benchmark's prompt (217 tokens) and its 64-token reply must fit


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
             "If you deleted it, make it again and write the llama service in it.", see=COMPOSE)
    text = path.read_text()
    committed = committed_text(f"work/{SLUG}/compose.yaml")
    if committed is None or committed != text:
        fail(f"Your work/{SLUG}/compose.yaml has changes that aren't committed, and the check reads "
             f"what Git has. Commit it: git add work/{SLUG} && git commit -m \"{SLUG}: llama.cpp "
             "in Compose\"", see=TASK1)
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
             "Check the indenting: 2 spaces per level, a space after each colon, and a space "
             "after each - of a list.", see=COMPOSE)
    if not data:
        fail("compose.yaml has no services yet (it's only comments). Task 1: write the llama "
             "service, with its image, command, port and volume.", see=COMPOSE)
    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
        fail("compose.yaml should start with services: at the left edge, with the llama service "
             "indented under it.", see=COMPOSE)
    return data


def llama_service(data):
    services = data["services"]
    if "llama" not in services:
        names = ", ".join(map(str, services)) or "none"
        fail(f"compose.yaml has no service called llama (it has: {names}). Name it exactly "
             "llama: the lesson's commands (docker compose logs llama ...) use that name.",
             see=COMPOSE)
    llama = services["llama"]
    if not isinstance(llama, dict):
        fail("The llama service has nothing under it. Its settings (image:, command:, ports:, "
             "volumes:) go on the lines under llama:, indented 2 spaces more.", see=COMPOSE)
    return llama


def test_image_is_pinned():
    """the llama service runs llama.cpp's server image, pinned to v1.2.0"""
    llama = llama_service(load_compose())
    image = str(llama.get("image") or "").strip()
    if not image:
        fail(f"The llama service has no image:. Write image: {IMAGE}.", see=COMPOSE)
    name, _, tag = image.rpartition(":") if ":" in image.split("/")[-1] else (image, "", "")
    if name != "ghcr.io/ggml-org/llama.cpp":
        fail(f"The llama service runs {image}. llama.cpp's own images are on GitHub's registry: "
             f"write image: {IMAGE}.", see=COMPOSE)
    if tag in ("", "latest", "server", "full", "light"):
        why = ("only has the command-line tools, not the server" if tag in ("light", "full")
               else "means whatever version is newest on the day you pull it, so it can change "
               "under you")
        fail(f"The llama service runs {image}, which {why}. Pin the server's version: "
             f"image: {IMAGE}.", see=COMPOSE)
    if re.search(r"cuda|rocm|vulkan|musa|intel", tag):
        fail(f"The llama service runs {image}, a build for a GPU this module doesn't use. Run "
             f"the CPU server: image: {IMAGE}.", see=COMPOSE)
    if tag != "server-v1.2.0":
        fail(f"The llama service runs {image}. This module pins {IMAGE}: the lesson's flags and "
             f"replies are that version's.", see=COMPOSE)


def test_command_serves_the_pinned_model():
    """its command downloads the pinned GGUF (a fixed revision) and serves 4 slots"""
    llama = llama_service(load_compose())
    if "command" not in llama:
        fail("The llama service has no command:, so the server doesn't know which model to "
             "load. Add the command list from the lesson: --model-url, --model, --alias, "
             "--parallel and --ctx-size, each followed by its value.", see=COMPOSE)
    args = command_args(llama["command"])
    if args and args[0].endswith("llama-server"):
        fail("Your command starts with llama-server, but the image already starts it (its "
             "entrypoint), so the server would get llama-server as an argument. Begin the "
             "command with the first flag, --model-url.", see=COMPOSE)
    if flag_value(args, FLAGS["hf"]) is not None:
        fail("Your command uses -hf (--hf-repo), which downloads whatever the repository's "
             "newest files are: it can't pin a revision. Use --model-url with the revision in "
             f"the address instead:\n  - --model-url\n  - {MODEL_URL}", see=COMPOSE)
    url = flag_value(args, FLAGS["model_url"])
    if not url:
        fail("Your command has no --model-url, so the server has no model to download. Add:\n"
             f"  - --model-url\n  - {MODEL_URL}", see=COMPOSE)
    if f"huggingface.co/{REPO}/" not in url:
        fail(f"Your --model-url is {url}, but this module serves the file from {REPO}: "
             f"{MODEL_URL}", see=GGUF_SECTION)
    if "/blob/" in url:
        fail("Your --model-url has /blob/ in it: that's the Hub's web page about the file, not "
             "the file. Use /resolve/ in its place.", see=COMPOSE)
    m = re.search(r"/resolve/([^/]+)/(.+)$", url)
    if not m:
        fail(f"Your --model-url is {url}. Write it as the lesson does: the repository, then "
             f"/resolve/, the revision and the file: {MODEL_URL}", see=COMPOSE)
    revision, filename = m.groups()
    if revision != REVISION:
        fail(f"Your --model-url downloads the revision {revision!r}. A branch name like main "
             "can change under you; pin the commit the lesson gives, "
             f"{REVISION}, so you get the same file every time.", see=COMPOSE)
    if filename != GGUF:
        fail(f"Your --model-url downloads {filename}, but this module serves the 4-bit file, "
             f"{GGUF} (271 MB).", see=GGUF_SECTION)
    path = flag_value(args, FLAGS["model"])
    if not path:
        fail("Your command has no --model. It says where to keep the downloaded file, in the "
             f"volume: --model, then /models/{GGUF}.", see=COMPOSE)
    if not path.startswith("/") or not path.endswith(".gguf"):
        fail(f"Your --model is {path}. Give the full path of a .gguf file inside the container, "
             f"in the volume's folder: /models/{GGUF}.", see=COMPOSE)
    parallel = flag_value(args, FLAGS["parallel"])
    if parallel is None:
        fail("Your command has no --parallel, so llama.cpp picks the number of slots itself. "
             f"Set it: --parallel, then \"{SLOTS}\" (in quotes: Compose wants text in a "
             "command list).", see=SLOTS_SECTION)
    if parallel.strip() != str(SLOTS):
        fail(f"Your command asks for --parallel {parallel}, and this module serves {SLOTS} "
             "slots: 4 requests generate at once, the rest wait.", see=SLOTS_SECTION)
    ctx = flag_value(args, FLAGS["ctx"])
    if ctx is None:
        fail("Your command has no --ctx-size. Set the context for all the slots together: "
             "--ctx-size, then \"8192\", which gives each of the 4 slots 2048 tokens.",
             see=SLOTS_SECTION)
    if not ctx.strip().isdigit():
        fail(f"Your --ctx-size is {ctx!r}: it should be a whole number of tokens, like 8192.",
             see=SLOTS_SECTION)
    if int(ctx) < SLOTS * MIN_CTX_PER_SLOT:
        fail(f"Your --ctx-size is {ctx}, shared by {SLOTS} slots: {int(ctx) // SLOTS} tokens "
             "each, too few for the benchmark's prompt and reply. Use 8192 (2048 each).",
             see=SLOTS_SECTION)


def test_port_and_volume():
    """port 8080 is published, and a named volume keeps the model file"""
    data = load_compose()
    llama = llama_service(data)
    ports = llama.get("ports") or []
    if not isinstance(ports, list):
        fail("ports: takes a list: a line `- \"127.0.0.1:8080:8080\"` under it.", see=COMPOSE)

    def target(port):
        if isinstance(port, dict):
            return str(port.get("target"))
        parts = str(port).split(":")
        return parts[-1].split("/")[0] if len(parts) >= 2 else None

    if not any(target(p) == "8080" for p in ports):
        shown = ", ".join(map(str, ports)) or "none"
        fail(f"The llama service publishes {shown}, but the server listens on port 8080 inside "
             "the container: `- \"127.0.0.1:8080:8080\"` under ports: (the last number is the "
             "container's; if 8080 is taken on your computer, change only the first one).",
             see=COMPOSE)
    args = command_args(llama.get("command"))
    path = flag_value(args, FLAGS["model"]) or f"/models/{GGUF}"
    folder = posixpath.dirname(path)
    volumes = llama.get("volumes") or []
    mounts = []
    for v in volumes if isinstance(volumes, list) else []:
        if isinstance(v, dict):
            mounts.append((str(v.get("source") or ""), str(v.get("target") or "")))
        else:
            parts = str(v).split(":")
            if len(parts) >= 2:
                mounts.append((parts[0], parts[1]))
    sources = [source for source, where in mounts if where.rstrip("/") == folder]
    if not sources:
        fail(f"The llama service keeps no volume at {folder}, the folder of your --model, so "
             "the 271 MB file would be downloaded again each time the container is made again. "
             f"Add `- llama-models:{folder}` under volumes:.", see=COMPOSE)
    source = sources[0]
    if source.startswith((".", "/", "~")):
        fail(f"The llama service mounts {source}, a folder on your computer, at {folder}. Use a "
             f"named volume instead (`- llama-models:{folder}`), so the model file stays out of "
             "your course folder, and out of Git.", see=COMPOSE)
    declared = data.get("volumes") or {}
    if not isinstance(declared, dict) or source not in declared:
        fail(f"The llama service uses the volume {source}, but compose.yaml doesn't declare it, "
             "and Compose stops with \"refers to undefined volume\". Add, at the left edge:\n"
             f"volumes:\n  {source}:", see=COMPOSE)
