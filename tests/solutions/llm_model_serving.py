"""Reference solution for llm-model-serving: serve a model, in 5 tasks (Tasks 1-4 required, 5
optional). Task 4 runs the benchmark on the learner's own llama.cpp server: its record is
live_run.json, with results.json. Task 5 is the vLLM notebook, run on a free GPU.

The learner's files are compose.yaml (Task 1), the starter's serve.py with its parts filled in
(Tasks 2 and 3), and the notebook vllm.ipynb with its TODOs filled in (Task 5). `build(**parts)`
swaps a part of serve.py for other code, so a module test can plant one mistake and keep
everything else right.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "llm-model-serving"
STARTER = (ROOT / f"modules/{SLUG}/starter/serve.py").read_text()
NOTEBOOK = (ROOT / f"modules/{SLUG}/starter/vllm.ipynb").read_text()
FILE = f"work/{SLUG}/serve.py"
SECTION = "# ---------------------------------------------------------------------------------------------\n"


def _between(start: str, end: str) -> str:
    begin = STARTER.index(start)
    return STARTER[begin:STARTER.index(end, begin)]


# What the starter has in place of each part, word for word.
STUBS = {
    "server_root": _between("def server_root(", "def wait_until_ready("),
    "wait_until_ready": _between("def wait_until_ready(", "def server_info("),
    "server_info": _between("def server_info(", "def complete("),
    "complete": _between("def complete(", SECTION + "# Task 3"),
    "run_batch": _between("def run_batch(", "def benchmark("),
    "benchmark": _between("def benchmark(", "def find_knee("),
    "find_knee": _between("def find_knee(", "def measure("),
    "measure": _between("def measure(", SECTION + "# Given"),
}

SERVER_ROOT = '''def server_root(base_url):
    return base_url.rstrip("/").removesuffix("/v1")


'''

WAIT_UNTIL_READY = '''def wait_until_ready(root, timeout=READY_TIMEOUT, interval=POLL_SECONDS):
    started = time.perf_counter()
    told = False
    while True:
        try:
            response = httpx.get(root + "/health", timeout=10)
        except httpx.TransportError:
            response = None  # nothing answers yet: the server is still starting
        if response is not None and response.status_code == 200:
            try:
                ok = response.json().get("status") == "ok"
            except (ValueError, AttributeError):
                ok = False
            if not ok:
                raise ServeError(f"{root}/health answered 200, but not with "
                                 f"{{\\"status\\": \\"ok\\"}}: {response.text[:200]}")
            return round(time.perf_counter() - started, 1)
        if response is not None and response.status_code != 503:
            raise ServeError(f"{root}/health answered {response.status_code}: "
                             f"{response.text[:200]}")
        if response is not None and not told:
            print("The server is loading the model...", file=sys.stderr)
            told = True
        if time.perf_counter() - started > timeout:
            raise ServeError(f"the server at {root} wasn't ready after {timeout} seconds")
        time.sleep(interval)


'''

SERVER_INFO = '''def server_info(root):
    response = httpx.get(root + "/props", timeout=10)
    response.raise_for_status()
    props = response.json()
    return {"model": props["model_alias"], "model_path": props["model_path"],
            "slots": props["total_slots"],
            "context_per_slot": props["default_generation_settings"]["n_ctx"]}


'''

COMPLETE = '''def complete(client, model, prompt, max_tokens=MAX_TOKENS, **options):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0, **options}
    started = time.perf_counter()
    response = client.post("/chat/completions", json=body)
    seconds = time.perf_counter() - started
    if response.is_error:
        raise ServeError(f"the model server answered {response.status_code}: {response.text}")
    reply = response.json()
    timings = reply.get("timings", {})
    return {"text": reply["choices"][0]["message"]["content"],
            "prompt_tokens": reply["usage"]["prompt_tokens"],
            "completion_tokens": reply["usage"]["completion_tokens"],
            "seconds": seconds,
            "prefill_per_second": timings.get("prompt_per_second"),
            "decode_per_second": timings.get("predicted_per_second")}


'''

RUN_BATCH = '''def run_batch(client, model, n, prompt=BENCH_PROMPT):
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=n) as pool:
        futures = [pool.submit(complete, client, model, prompt, **BENCH_OPTIONS)
                   for _ in range(n)]
        replies = [future.result() for future in futures]
    seconds = time.perf_counter() - started
    tokens = sum(reply["completion_tokens"] for reply in replies)
    return {"requests": n, "seconds": round(seconds, 2), "completion_tokens": tokens,
            "tokens_per_second": round(tokens / seconds, 1),
            "mean_latency": round(sum(reply["seconds"] for reply in replies) / n, 2),
            "prefill_per_second": round(sum(r["prefill_per_second"] for r in replies) / n, 1),
            "decode_per_second": round(sum(r["decode_per_second"] for r in replies) / n, 1)}


'''

BENCHMARK = '''def benchmark(client, model, levels=LEVELS, prompt=BENCH_PROMPT):
    complete(client, model, prompt, **BENCH_OPTIONS)  # the warm-up: not timed
    rows = []
    for n in levels:
        row = run_batch(client, model, n, prompt)
        print(f"{n} at once: {row['tokens_per_second']} tokens/s, "
              f"mean latency {row['mean_latency']} s")
        rows.append(row)
    return rows


'''

FIND_KNEE = '''def find_knee(rows, gain=KNEE_GAIN):
    for before, after in zip(rows, rows[1:]):
        if after["tokens_per_second"] < before["tokens_per_second"] * gain:
            return before["requests"]
    return rows[-1]["requests"]


'''

MEASURE = '''def measure(client, base_url, model, path=RESULTS):
    root = server_root(base_url)
    wait_until_ready(root)
    server = server_info(root)
    rows = benchmark(client, model)
    data = {"server": server, "rows": rows, "knee": find_knee(rows)}
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    return data


'''

TASK2 = {"server_root": SERVER_ROOT, "wait_until_ready": WAIT_UNTIL_READY,
         "server_info": SERVER_INFO, "complete": COMPLETE}
TASK3 = {**TASK2, "run_batch": RUN_BATCH, "benchmark": BENCHMARK, "find_knee": FIND_KNEE,
         "measure": MEASURE}
PARTS = TASK3


def build(**parts: str) -> str:
    """serve.py with these parts filled in (and every other part as the starter has it)."""
    code = STARTER
    for name, text in parts.items():
        assert code.count(STUBS[name]) == 1, name
        code = code.replace(STUBS[name], text)
    return code


SOLUTION = build(**PARTS)

MODEL_URL = ("https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF/resolve/"
             "7be6f65f1db715fe5dc5a4634c0d459b4eed42ec/SmolLM2-360M-Instruct-Q4_K_M.gguf")

COMPOSE = f"""services:
  llama:
    image: ghcr.io/ggml-org/llama.cpp:server-v1.2.0
    command:
      - --model-url
      - {MODEL_URL}
      - --model
      - /models/SmolLM2-360M-Instruct-Q4_K_M.gguf
      - --alias
      - smollm2-360m-instruct
      - --parallel
      - "4"
      - --ctx-size
      - "8192"
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - llama-models:/models

volumes:
  llama-models:
"""


def write(learner: Path, compose: str | None = COMPOSE, **parts: str) -> None:
    """compose.yaml, and serve.py with every part, then these parts swapped in."""
    write_only(learner, compose=compose, **{**PARTS, **parts})


def write_only(learner: Path, compose: str | None = COMPOSE, **parts: str) -> None:
    """serve.py with only these parts filled in; compose.yaml (None: the starter's)."""
    folder = learner / "work" / SLUG
    (folder / "serve.py").write_text(build(**parts))
    if compose is not None:
        (folder / "compose.yaml").write_text(compose)


def _commit(learner: Path, *paths: str, message: str) -> None:
    subprocess.run(["git", "add", *paths], cwd=learner, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "commit", "-q", "-m", message], cwd=learner, check=True)


# ---------------------------------------------------------------------------------------------
# Task 4: the record `uv run course live llm-model-serving` writes, as the course's own run of
# this reference wrote it (llama.cpp v1.2.0 in Docker on an M1 Mac, 2026-12-22)

LIVE = f"work/{SLUG}/live_run.json"
RESULTS = f"work/{SLUG}/results.json"
REAL_MODEL = "smollm2-360m-instruct"
PREVIEW = ("In a beginner's programming course, a commit is like a snapshot of your project at a "
           "specific moment. It's a way to remember what you did and why. A branch is a name that "
           "points to a specific commit. When you commit on a branch, it moves forward to the new "
           "commit. Merging is like")


def live_call(path: str, model: str | None = REAL_MODEL, *, status: int = 200,
              tokens: int = 64, seconds: float = 5.0) -> dict:
    chat = path.endswith("/chat/completions")
    return {"path": path, "status": status, "model": model if chat else None,
            "response_id": "chatcmpl-NwBHdn7Cx7fWT1VroJpWnmWfq37Fl9Ry" if chat else None,
            "finish_reason": "length" if chat else None,
            "usage": {"completion_tokens": tokens, "prompt_tokens": 217,
                      "total_tokens": 217 + tokens, "prompt_tokens_details": {"cached_tokens": 0}}
            if chat else None,
            "reply_preview": PREVIEW if chat else None, "seconds": seconds, "message_count": 1 if chat else None}


# The seconds of each call in the course's run: /health, /props, the warm-up, then 1, 2, 4 and 8
# at once. The last 8 came back in two groups of 4: the server has 4 slots.
LIVE_SECONDS = [0.019, 0.008, 3.719, 4.972, 7.456, 7.446, 13.271, 13.271, 13.269, 13.27,
                12.584, 12.584, 12.581, 12.58, 25.879, 25.878, 25.874, 25.875]


def _live_calls(model: str = REAL_MODEL) -> list[dict]:
    paths = ["/health", "/props"] + ["/v1/chat/completions"] * 16
    return [live_call(path, model, seconds=seconds) for path, seconds in zip(paths, LIVE_SECONDS)]


LIVE_CALLS = _live_calls()


def live_results(model: str = REAL_MODEL) -> dict:
    """results.json from the same run."""
    rows = [{"requests": n, "seconds": s, "completion_tokens": 64 * n, "tokens_per_second": t,
             "mean_latency": lat, "prefill_per_second": p, "decode_per_second": d}
            for n, s, t, lat, p, d in [(1, 5.0, 12.8, 4.98, 77.2, 29.1),
                                       (2, 7.48, 17.1, 7.46, 42.2, 27.4),
                                       (4, 13.28, 19.3, 13.28, 23.5, 15.4),
                                       (8, 25.89, 19.8, 19.24, 26.0, 13.7)]]
    return {"server": {"model": model, "model_path": "/models/SmolLM2-360M-Instruct-Q4_K_M.gguf",
                       "slots": 4, "context_per_slot": 2048},
            "rows": rows, "knee": 2}


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True,
                   results: dict | None = None, **top) -> None:
    record = {"slug": SLUG, "when": "2026-12-22T14:00:00Z", "upstream_host": "localhost:8080",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    (learner / RESULTS).write_text(json.dumps(results or live_results(), indent=2) + "\n")
    if commit:
        _commit(learner, LIVE, RESULTS, message="Live run")


# ---------------------------------------------------------------------------------------------
# Task 5: the notebook, run on a free T4 (built here from the owner's Colab numbers, 2026-12-20)

NOTEBOOK_FILE = f"work/{SLUG}/vllm.ipynb"
GPU_RUN = f"work/{SLUG}/gpu_serving_run.json"
GPU_TABLE = [(1, 216.4, 0.59), (2, 384.2, 0.66), (4, 714.0, 0.71), (8, 993.1, 1.02),
             (16, 1476.3, 1.36), (32, 1871.2, 2.1)]

# The TODOs of the starter notebook, and what replaces each.
NOTEBOOK_TODOS = {
    "server = ...  # TODO 1": (
        'server = subprocess.Popen(\n'
        '    ["vllm", "serve", MODEL, "--revision", REVISION, "--dtype", "half",\n'
        '     "--max-model-len", "2048", "--gpu-memory-utilization", "0.6", "--port", "8000"],\n'
        '    stdout=log, stderr=subprocess.STDOUT)'),
    "    raise NotImplementedError(\"TODO 2: write wait_until_ready()\")": (
        '    while time.perf_counter() - launched < timeout:\n'
        '        if server.poll() is not None:\n'
        '            raise RuntimeError("vLLM stopped: read vllm.log")\n'
        '        try:\n'
        '            if httpx.get(ROOT + "/health", timeout=5).status_code == 200:\n'
        '                return round(time.perf_counter() - launched, 1)\n'
        '        except httpx.TransportError:\n'
        '            pass\n'
        '        time.sleep(2)\n'
        '    raise RuntimeError(f"vLLM wasn\'t ready after {timeout} s: read vllm.log")'),
    "    raise NotImplementedError(\"TODO 3: write run_batch()\")": (
        '    started = time.perf_counter()\n'
        '    with ThreadPoolExecutor(max_workers=n) as pool:\n'
        '        replies = list(pool.map(lambda _: one_request(), range(n)))\n'
        '    seconds = time.perf_counter() - started\n'
        '    tokens = sum(tokens for tokens, _ in replies)\n'
        '    return {"requests": n, "tokens_per_second": round(tokens / seconds, 1),\n'
        '            "mean_latency": round(sum(s for _, s in replies) / n, 2)}'),
}


def notebook_solved() -> dict:
    """The starter notebook with its TODOs filled in (no outputs yet)."""
    text = NOTEBOOK
    nb = json.loads(text)
    for cell in nb["cells"]:
        source = "".join(cell["source"])
        for todo, code in NOTEBOOK_TODOS.items():
            source = source.replace(todo, code)
        cell["source"] = source.splitlines(keepends=True)
    return nb


def gpu_record(rows=GPU_TABLE, gpu: str = "Tesla T4", **changes) -> dict:
    record = {"gpu": gpu, "compute_capability": "7.5", "model": "HuggingFaceTB/SmolLM2-360M-Instruct",
              "versions": {"vllm": "0.35.0", "torch": "2.14.0"}, "max_tokens": 128,
              "startup_seconds": 138.2,
              "rows": [{"requests": n, "tokens_per_second": t, "mean_latency": lat}
                       for n, t, lat in rows]}
    record.update(changes)
    return record


def ran_notebook(record: dict | None = None, printed: dict | None = None) -> dict:
    """The solved notebook as Colab saves it after a run: each code cell with an output, and the
    benchmark and record cells printing what the run printed. `printed` overrides the record
    whose numbers the outputs show (to plant a record typed by hand)."""
    record = record or gpu_record()
    shown = printed or record
    nb = notebook_solved()
    table = "\n".join(f"{r['requests']:>7}  {r['tokens_per_second']:>8}  {r['mean_latency']:>8} s"
                      for r in shown["rows"])
    outputs = [f"name, memory.total [MiB], compute_cap\n{shown['gpu']}, 15360 MiB, 7.5\n",
               "Successfully installed vllm-0.35.0\n",
               "Started vLLM: its log goes to vllm.log\n",
               f"vLLM is ready after {shown['startup_seconds']} s\n",
               f"at once  tokens/s   latency\n{table}\n",
               json.dumps(shown, indent=1) + "\n"]
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    for i, cell in enumerate(code_cells):
        cell["execution_count"] = i + 1
        cell["outputs"] = [{"name": "stdout", "output_type": "stream",
                            "text": [outputs[min(i, len(outputs) - 1)]]}]
    return nb


def write_gpu_run(learner: Path, record: dict | None = None, notebook: dict | None = None,
                  commit: bool = True) -> None:
    record = record or gpu_record()
    (learner / NOTEBOOK_FILE).write_text(json.dumps(notebook or ran_notebook(record), indent=1) + "\n")
    (learner / GPU_RUN).write_text(json.dumps(record, indent=1) + "\n")
    if commit:
        _commit(learner, NOTEBOOK_FILE, GPU_RUN, message="vLLM on a free GPU")


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)
    write_gpu_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-4, as the lesson leaves them: Task 5 isn't done."""
    write(learner)
    write_live_run(learner)
