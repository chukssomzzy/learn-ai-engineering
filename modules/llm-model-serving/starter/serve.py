"""Serve an open model: call llama.cpp's server, and measure how fast it serves.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-model-serving

Then, in your first terminal:

    uv run python work/llm-model-serving/serve.py ask "What is a Git branch?"   # Task 2
    uv run python work/llm-model-serving/serve.py bench                         # Task 3

Task 4 runs `bench` on your own llama.cpp server: uv run course live llm-model-serving
"""

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent  # the course folder
RESULTS = HERE / "results.json"

TIMEOUT = 600  # seconds one request may take: 8 at once on a 2-core CPU can take a minute
READY_TIMEOUT = 600  # seconds to wait for the server: its first start downloads the model
POLL_SECONDS = 1  # seconds between two questions to /health
MAX_TOKENS = 64  # tokens each benchmark reply writes
LEVELS = (1, 2, 4, 8)  # how many requests to send at once, in turn
KNEE_GAIN = 1.25  # doubling the requests must add 25% throughput to be worth it
# llama.cpp's own request fields, for the benchmark only (see "A fair benchmark"):
# write exactly max_tokens tokens, and read the whole prompt every time.
BENCH_OPTIONS = {"ignore_eos": True, "cache_prompt": False}
BENCH_PROMPT = (
    "You are reviewing notes for a beginners' programming course. Here are the notes:\n"
    "A commit is a snapshot of your project at one moment. Git keeps every commit, so you can go "
    "back to any of them. Each commit has a message that says what changed and why. Small commits "
    "are easier to read, easier to review, and easier to undo. A branch is a name that points at a "
    "commit; when you commit on a branch, the name moves forward to the new commit. Merging joins "
    "the work of two branches. A conflict happens when both branches changed the same lines, and "
    "Git asks you to choose. Pushing sends your commits to a remote, such as GitHub, and pulling "
    "brings other people's commits to you. A pull request asks a teammate to review a branch "
    "before it is merged.\n"
    "Now write a short summary of these notes for a student who has never used Git, in plain words."
)


class ServeError(Exception):
    """Something went wrong talking to the model server; the message says what."""


def connect():
    """Given code. A client for the model server, the model's name and the base URL, from
    LLM_BASE_URL, LLM_API_KEY and LLM_MODEL: the .env in this folder first, then the one at the
    top of the course folder."""
    load_dotenv(HERE / ".env")
    load_dotenv(ROOT / ".env")
    missing = [n for n in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL") if not os.environ.get(n)]
    if missing:
        raise ServeError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                         "work/llm-model-serving/ (see the lesson).")
    base_url = os.environ["LLM_BASE_URL"]
    client = httpx.Client(base_url=base_url, timeout=TIMEOUT,
                          headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"})
    return client, os.environ["LLM_MODEL"], base_url


# ---------------------------------------------------------------------------------------------
# Task 2: call it as an OpenAI-compatible endpoint


def server_root(base_url):
    """The server's root address: base_url without a trailing / and without /v1."""
    raise NotImplementedError


def wait_until_ready(root, timeout=READY_TIMEOUT, interval=POLL_SECONDS):
    """Ask root + "/health" every `interval` seconds until it answers 200 with
    {"status": "ok"}. Give back the seconds waited, or raise ServeError after `timeout`."""
    raise NotImplementedError


def server_info(root):
    """What root + "/props" says about the server: a dictionary with "model", "model_path",
    "slots" and "context_per_slot"."""
    raise NotImplementedError


def complete(client, model, prompt, max_tokens=MAX_TOKENS, **options):
    """Send one prompt to /chat/completions and give back a dictionary: "text",
    "prompt_tokens", "completion_tokens", "seconds" (measured here), "prefill_per_second" and
    "decode_per_second" (from the reply's timings)."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 3: measure tokens per second and batching


def run_batch(client, model, n, prompt=BENCH_PROMPT):
    """Send n requests at once (with BENCH_OPTIONS) and give back one row: "requests",
    "seconds", "completion_tokens", "tokens_per_second", "mean_latency",
    "prefill_per_second" and "decode_per_second"."""
    raise NotImplementedError


def benchmark(client, model, levels=LEVELS, prompt=BENCH_PROMPT):
    """One warm-up request, then run_batch() for each number in levels. Give back the rows."""
    raise NotImplementedError


def find_knee(rows, gain=KNEE_GAIN):
    """The number of requests at once after which doubling them adds less than `gain` times the
    throughput; the last level's if it never stops paying."""
    raise NotImplementedError


def measure(client, base_url, model, path=RESULTS):
    """Wait for the server, read its props, run the benchmark and find the knee; write
    {"server": ..., "rows": ..., "knee": ...} to path and give it back."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Given code: printing, and the commands


def show_table(data):
    """Given code. Print the benchmark's rows and its knee."""
    server = data["server"]
    print(f"\n{server['model']}: {server['slots']} slots of {server['context_per_slot']} tokens")
    print(f"{'at once':>7}  {'tokens/s':>8}  {'mean latency':>12}  {'prefill/s':>9}  {'decode/s':>8}")
    for row in data["rows"]:
        print(f"{row['requests']:>7}  {row['tokens_per_second']:>8}  "
              f"{str(row['mean_latency']) + ' s':>12}  {row['prefill_per_second']:>9}  "
              f"{row['decode_per_second']:>8}")
    print(f"Knee: {data['knee']} at once. Past it, doubling the requests added less than "
          f"{round((KNEE_GAIN - 1) * 100)}% throughput.")


def main(argv):
    command = argv[1] if len(argv) > 1 else ""
    client, model, base_url = connect()
    if command == "ask" and len(argv) > 2:
        root = server_root(base_url)
        wait_until_ready(root)
        info = server_info(root)
        print(f"{info['model']}: {info['slots']} slots of {info['context_per_slot']} tokens")
        reply = complete(client, model, argv[2], max_tokens=200)
        print(reply["text"])
        print(f"\n{reply['prompt_tokens']} prompt tokens at {reply['prefill_per_second']:.1f} a "
              f"second, {reply['completion_tokens']} written at {reply['decode_per_second']:.1f} "
              f"a second, {reply['seconds']:.2f} s in all")
    elif command == "bench":
        show_table(measure(client, base_url, model))
    else:
        print(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv)
    except ServeError as err:
        sys.exit(f"ServeError: {err}")
