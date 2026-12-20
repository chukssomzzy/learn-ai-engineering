"""Reference solution for llm-open-models: go local, in 6 tasks (Tasks 1-5 required, 6 optional).
Task 5 runs the comparison on the learner's own Ollama: its record is live_run.json.

The learner's files are the starter's golocal.py with its parts filled in, plus compose.yaml and
.gitignore, which they write in Task 2. `build(**parts)` swaps a part of golocal.py for other
code, so a module test can plant one mistake and keep everything else right.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "llm-open-models"
STARTER = (ROOT / f"modules/{SLUG}/starter/golocal.py").read_text()
FILE = f"work/{SLUG}/golocal.py"


def _between(start: str, end: str) -> str:
    begin = STARTER.index(start)
    return STARTER[begin:STARTER.index(end, begin)]


SECTION = "# ---------------------------------------------------------------------------------------------\n"

# What the starter has in place of each part, word for word.
STUBS = {
    "memory_gb": _between("def memory_gb(", "def reasons_against("),
    "reasons_against": _between("def reasons_against(", "def pick_model("),
    "pick_model": _between("def pick_model(", SECTION + "# Task 2"),
    "hello": _between("def hello(", SECTION + "# Task 3"),
    "connect": _between("def connect(", "def chat("),
    "chat": _between("def chat(", "def ask("),
    "ask": _between("def ask(", SECTION + "# Task 4"),
    "ollama_root": _between("def ollama_root(", "def model_facts("),
    "model_facts": _between("def model_facts(", "def tokens_per_second("),
    "tokens_per_second": _between("def tokens_per_second(", "def score_reply("),
    "score_reply": _between("def score_reply(", "def quality("),
    "quality": _between("def quality(", "def compare("),
    "compare": _between("def compare(", SECTION + "# Task 6"),
    "compare_hosted": _between("def compare_hosted(", SECTION + "# Given"),
}

MEMORY_GB_FN = '''def memory_gb(parameters, bits=Q4_BITS):
    return parameters * bits / 8 / 1e9 + OVERHEAD_GB


'''

REASONS_AGAINST = '''def reasons_against(model, budget_gb=MEMORY_GB, licences=OPEN_LICENCES):
    reasons = []
    if model["gated"]:
        reasons.append("gated")
    if model["licence"] not in licences:
        reasons.append(f"licence {model['licence']}")
    if not model["ollama"]:
        reasons.append("not in Ollama's library")
    need = memory_gb(model["parameters"])
    if need > budget_gb:
        reasons.append(f"needs about {need:.1f} GB")
    return reasons


'''

PICK_MODEL = '''def pick_model(models, budget_gb=MEMORY_GB, licences=OPEN_LICENCES):
    passed = []
    for model in models:
        reasons = reasons_against(model, budget_gb, licences)
        if reasons:
            print(f"  no   {model['id']}: {', '.join(reasons)}")
        else:
            passed.append(model)
    if not passed:
        print("No model passes every rule.")
        return None
    passed.sort(key=lambda model: (model["parameters"], -model["downloads"]))
    best = passed[0]
    print(f"Pick: {best['id']} ({best['parameters'] / 1e6:.0f}M parameters, about "
          f"{memory_gb(best['parameters']):.1f} GB, licence {best['licence']}, "
          f"in Ollama as {best['ollama']}, revision {best['revision'][:7]})")
    return best


'''

HELLO_FN = '''def hello(base_url, model):
    response = httpx.post(base_url.rstrip("/") + "/chat/completions",
                          headers={"Authorization": "Bearer ollama"},
                          json={"model": model, "messages": [{"role": "user", "content": HELLO}]},
                          timeout=TIMEOUT)
    if response.is_error:
        raise LocalError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]["content"]


'''

CONNECT = '''def connect(prefix="LLM_", timeout=TIMEOUT):
    load_dotenv(HERE / ".env")
    load_dotenv(ROOT / ".env")
    names = [prefix + "BASE_URL", prefix + "API_KEY", prefix + "MODEL"]
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        raise LocalError(f"{', '.join(missing)} isn't set: see the lesson's .env section.")
    base_url, key, model = (os.environ[name] for name in names)
    client = httpx.Client(base_url=base_url, timeout=timeout,
                          headers={"Authorization": f"Bearer {key}"})
    return client, model


'''

CHAT = '''def chat(client, model, messages, **options):
    body = {"model": model, "messages": messages, **options}
    try:
        return post(client, body)
    except httpx.TimeoutException:
        print("(no answer in time: the model may still be loading. Trying once more.)",
              file=sys.stderr)
        return post(client, body)


'''

ASK = '''def ask(client, model, question):
    messages = [{"role": "system", "content": ASSISTANT_SYSTEM},
                {"role": "user", "content": question}]
    reply = chat(client, model, messages)
    return reply["choices"][0]["message"]["content"]


'''

OLLAMA_ROOT = '''def ollama_root(base_url):
    root = base_url.rstrip("/")
    if root.endswith("/v1"):
        root = root[:-3]
    return root


'''

MODEL_FACTS = '''def model_facts(root, name):
    tags = httpx.get(root + "/api/tags", timeout=TIMEOUT)
    tags.raise_for_status()
    found = [m for m in tags.json()["models"] if m["name"] == name]
    if not found:
        raise LocalError(f"Ollama hasn't got {name}: pull it first.")
    show = httpx.post(root + "/api/show", json={"model": name}, timeout=TIMEOUT)
    show.raise_for_status()
    info = show.json()
    size = found[0]["size"]
    parameters = info["model_info"]["general.parameter_count"]
    return {"name": name, "size_mb": round(size / 1e6),
            "quantization": info["details"]["quantization_level"],
            "parameters": parameters, "bits_per_weight": round(size * 8 / parameters, 2)}


'''

TOKENS_PER_SECOND = '''def tokens_per_second(client, model, prompts=SPEED_PROMPTS):
    chat(client, model, [{"role": "user", "content": prompts[0]}], max_tokens=SPEED_MAX_TOKENS)
    tokens = 0
    seconds = 0.0
    for prompt in prompts:
        started = time.perf_counter()
        reply = chat(client, model, [{"role": "user", "content": prompt}],
                     max_tokens=SPEED_MAX_TOKENS)
        seconds += time.perf_counter() - started
        tokens += reply["usage"]["completion_tokens"]
    return round(tokens / seconds, 1)


'''

SCORE_REPLY = '''def score_reply(text, lesson):
    try:
        answer = json.loads(text)
    except ValueError:
        return False, False
    if not isinstance(answer, dict) or not isinstance(answer.get("lesson"), str):
        return False, False
    return True, answer["lesson"] == lesson


'''

QUALITY = '''def quality(client, model, questions, examples):
    valid = 0
    right = 0
    for question in questions:
        messages = finder_messages(question["question"], examples)
        reply = chat(client, model, messages, temperature=0)
        text = reply["choices"][0]["message"]["content"] or ""
        ok, correct = score_reply(text, question["lesson"])
        valid += ok
        right += correct
    return {"valid_json": valid / len(questions), "lesson_accuracy": right / len(questions)}


'''

COMPARE = '''def compare(client, root, models=MODELS, path=RESULTS):
    questions = load_questions(QUESTION_IDS)
    examples = load_questions(EXAMPLE_IDS)
    rows = []
    for name in models:
        print(f"Measuring {name}...", flush=True)
        row = model_facts(root, name)
        row["tokens_per_second"] = tokens_per_second(client, name)
        row.update(quality(client, name, questions, examples))
        rows.append(row)
    with open(path, "w") as f:
        json.dump({"questions": QUESTION_IDS, "models": rows}, f, indent=2)
    return rows


'''

COMPARE_HOSTED = '''def compare_hosted(client, model, path=RESULTS):
    questions = load_questions(QUESTION_IDS)
    examples = load_questions(EXAMPLE_IDS)
    row = {"name": model, "tokens_per_second": tokens_per_second(client, model)}
    row.update(quality(client, model, questions, examples))
    with open(path) as f:
        data = json.load(f)
    data["hosted"] = row
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    return row


'''

PARTS = {"memory_gb": MEMORY_GB_FN, "reasons_against": REASONS_AGAINST, "pick_model": PICK_MODEL,
         "hello": HELLO_FN, "connect": CONNECT, "chat": CHAT, "ask": ASK,
         "ollama_root": OLLAMA_ROOT, "model_facts": MODEL_FACTS,
         "tokens_per_second": TOKENS_PER_SECOND, "score_reply": SCORE_REPLY, "quality": QUALITY,
         "compare": COMPARE, "compare_hosted": COMPARE_HOSTED}
TASK1 = {k: PARTS[k] for k in ("memory_gb", "reasons_against", "pick_model")}
TASK2 = {**TASK1, "hello": HELLO_FN}
TASK3 = {**TASK2, "connect": CONNECT, "chat": CHAT, "ask": ASK}
TASK4 = {**TASK3, **{k: PARTS[k] for k in ("ollama_root", "model_facts", "tokens_per_second",
                                            "score_reply", "quality", "compare")}}


def build(**parts: str) -> str:
    """golocal.py with these parts filled in (and every other part as the starter has it)."""
    code = STARTER
    for name, text in parts.items():
        assert code.count(STUBS[name]) == 1, name
        code = code.replace(STUBS[name], text)
    return code


SOLUTION = build(**PARTS)

COMPOSE = """services:
  ollama:
    image: ollama/ollama:0.40.24
    ports:
      - "127.0.0.1:11434:11434"
    volumes:
      - ollama-models:/root/.ollama

volumes:
  ollama-models:
"""

GITIGNORE = """# Model files: weights go to the Hugging Face Hub, Git LFS or an artifact store.
# Commit the script, its config and its results.
*.gguf
*.safetensors
*.bin
models/
.ollama/
"""


def write(learner: Path, **parts: str) -> None:
    """golocal.py with every part, then these parts swapped in; compose.yaml and .gitignore."""
    write_only(learner, **{**PARTS, **parts})


def write_only(learner: Path, compose: str | None = COMPOSE, gitignore: str | None = GITIGNORE,
               **parts: str) -> None:
    """golocal.py with only these parts filled in."""
    (learner / FILE).write_text(build(**parts))
    folder = learner / "work" / SLUG
    if compose is not None:
        (folder / "compose.yaml").write_text(compose)
    if gitignore is not None:
        (folder / ".gitignore").write_text(gitignore)


# ---------------------------------------------------------------------------------------------
# Task 5: the record `uv run course live llm-open-models` writes, built here (never run)

LIVE = f"work/{SLUG}/live_run.json"
RESULTS = f"work/{SLUG}/results.json"


def live_call(path: str, model: str | None = None, *, status: int = 200,
              preview: str | None = '{"lesson": "git-commits"}', tokens: int = 9,
              seconds: float = 0.4) -> dict:
    chat = path.endswith("/chat/completions")
    return {"path": path, "status": status, "model": model if chat else None,
            "response_id": "chatcmpl-123" if chat else None,
            "finish_reason": "stop" if chat else None,
            "usage": {"prompt_tokens": 250, "completion_tokens": tokens,
                      "total_tokens": 250 + tokens}
            if chat else None,
            "reply_preview": preview if chat else None, "seconds": seconds,
            "message_count": 8 if chat else None}


# Each model's warm-up and two timed prompts: 64 tokens each, at about the speeds in
# live_results() (30.7, 42.5 and 23.9 tokens a second, measured by the client).
SPEED_SECONDS = {"smollm2:360m-instruct-q4_K_M": 2.0, "smollm2:360m-instruct-q8_0": 1.45,
                 "smollm2:360m-instruct-fp16": 2.6}


def _live_calls() -> list[dict]:
    calls = []
    for name, seconds in SPEED_SECONDS.items():
        calls += [live_call("/api/tags"), live_call("/api/show")]
        calls += [live_call("/v1/chat/completions", name, preview="A Git branch is a line of work",
                            tokens=64, seconds=seconds) for _ in range(3)]
        calls += [live_call("/v1/chat/completions", name) for _ in range(10)]
    return calls


LIVE_CALLS = _live_calls()


def live_results() -> dict:
    """results.json as the course's own live run wrote it (Ollama 0.40.24 in Docker on an M1 Mac,
    2026-12-19)."""
    rows = [{"name": n, "size_mb": s, "quantization": q, "parameters": 361821120,
             "bits_per_weight": b, "tokens_per_second": t, "valid_json": 1.0,
             "lesson_accuracy": a}
            for n, s, q, b, t, a in [("smollm2:360m-instruct-q4_K_M", 271, "Q4_K_M", 5.98, 30.7, 0.2),
                                     ("smollm2:360m-instruct-q8_0", 386, "Q8_0", 8.54, 42.5, 0.3),
                                     ("smollm2:360m-instruct-fp16", 726, "F16", 16.04, 23.9, 0.3)]]
    return {"questions": ["q001", "q077", "q137", "q214", "q273", "q343", "q412", "q481", "q139",
                          "q415"], "models": rows}


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True,
                   results: dict | None = None, **top) -> None:
    record = {"slug": SLUG, "when": "2026-12-19T10:00:00Z", "upstream_host": "localhost:11434",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    (learner / RESULTS).write_text(json.dumps(results or live_results(), indent=2) + "\n")
    if commit:
        subprocess.run(["git", "add", LIVE, RESULTS], cwd=learner, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def hosted_results() -> dict:
    data = live_results()
    # A made-up hosted row, for the checks only: the lesson never shows it as measured.
    data["hosted"] = {"name": "gemini-3.5-flash-lite", "tokens_per_second": 180.0,
                      "valid_json": 1.0, "lesson_accuracy": 0.8}
    return data


def write_hosted(learner: Path, commit: bool = True) -> None:
    (learner / RESULTS).write_text(json.dumps(hosted_results(), indent=2) + "\n")
    if commit:
        subprocess.run(["git", "add", RESULTS], cwd=learner, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "commit", "-q", "-m", "Hosted model"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)
    write_hosted(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-5, as the lesson leaves them: Task 6 isn't done."""
    write_only(learner, **TASK4)
    write_live_run(learner)
