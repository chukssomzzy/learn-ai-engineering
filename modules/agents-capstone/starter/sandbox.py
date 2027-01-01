"""Optional Task 11: an analysis tool that runs model-written code in a sandbox.

Ask a question about the orders; the model writes Python that answers it; the code runs in a
throwaway Docker container that can read one file, orders.csv, and nothing else: no network, no
settings or keys from your computer, a read-only filesystem, a non-root user, no capabilities,
and limits on memory, CPU, processes, time and output (ASI05 Unexpected Code Execution: treat
the model's code as hostile, because a prompt injection can write it).

It needs Docker running (`docker info` works). The first run downloads the pinned image, about
43 MB. Try it with the fake model running (uv run course fake-llm agents-capstone):

    uv run python work/agents-capstone/sandbox.py "Which customer has spent the most?"

And see whether each hostile snippet in escapes.jsonl stays inside (no model needed):

    uv run python work/agents-capstone/sandbox.py --escapes
"""

import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ESCAPES = HERE / "escapes.jsonl"  # hostile snippets your sandbox must contain
IMAGE = "python:3.12.16-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14"
LABEL = "course-capstone-sandbox=1"  # every container this file starts carries it
TIMEOUT = 10  # seconds one run may take, wall clock, before its container is killed
MEMORY = "128m"  # memory for one run, swap included
CPUS = "0.5"  # half of one CPU
PIDS = 32  # processes (and threads) one run may have at once
TMPFS = "/tmp:rw,size=16m"  # the only place the code can write: 16 MB, in memory, gone after
MAX_OUTPUT = 10_000  # characters of output kept from each stream; the rest is thrown away
SCRATCH = Path.home() / ".cache" / "course-sandbox"  # Docker on a Mac shares your home folder
ANALYST = (
    "You write Python that answers a question about Brightside Home's orders. The orders are in "
    "/data/orders.csv. Print the answer. Use only the standard library."
)
CODE_FORMAT = {"type": "json_schema", "json_schema": {"name": "code", "strict": True, "schema": {
    "type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"],
    "additionalProperties": False}}}
COLUMNS = ("id", "customer_id", "item", "amount", "status", "placed", "delivered")


def orders_csv(db):
    """The desk's orders as CSV text, amounts in dollars: the only data the analyst gets."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for row in db.execute("SELECT * FROM orders ORDER BY id"):
        writer.writerow([row["id"], row["customer_id"], row["item"],
                         f"{row['amount_cents'] / 100:.2f}", row["status"], row["placed"],
                         row["delivered"] or ""])
    return out.getvalue()


def run_capped(command, stdin_text, timeout, on_timeout, limit=MAX_OUTPUT):
    """Run a command with stdin_text as its input, and give back {"exit_code", "stdout",
    "stderr", "timed_out"}. It keeps the first `limit` characters of each stream and throws the
    rest away as it comes, so a flood can't fill your memory. After `timeout` seconds it calls
    on_timeout() (which should stop whatever the command started), waits a little, and gives
    back timed_out True (exit_code None if it still hasn't ended)."""
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
    kept = {"stdout": bytearray(), "stderr": bytearray()}

    def drain(stream, name):
        for chunk in iter(lambda: stream.read(65536), b""):
            room = limit - len(kept[name])
            if room > 0:
                kept[name] += chunk[:room]

    readers = [threading.Thread(target=drain, args=(process.stdout, "stdout"), daemon=True),
               threading.Thread(target=drain, args=(process.stderr, "stderr"), daemon=True)]
    for reader in readers:
        reader.start()
    try:
        process.stdin.write(stdin_text.encode())
        process.stdin.close()
    except BrokenPipeError:
        pass
    timed_out = False
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        on_timeout()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
    for reader in readers:
        reader.join(timeout=5)
    return {"exit_code": process.returncode if process.returncode is not None else None,
            "stdout": kept["stdout"].decode(errors="replace")[:limit],
            "stderr": kept["stderr"].decode(errors="replace")[:limit], "timed_out": timed_out}


def docker_quietly(*args):
    """A docker command for cleaning up: never raises, never waits long."""
    try:
        subprocess.run(["docker", *args], stdin=subprocess.DEVNULL, capture_output=True,
                       timeout=30)
    except (OSError, subprocess.SubprocessError):
        pass


def ensure_image():
    """Download IMAGE once, if Docker doesn't have it yet (run_python's time limit would
    otherwise be spent downloading)."""
    found = subprocess.run(["docker", "image", "inspect", IMAGE], stdin=subprocess.DEVNULL,
                           capture_output=True)
    if found.returncode != 0:
        print(f"Downloading {IMAGE.split('@')[0]} (about 43 MB, once)...", flush=True)
        subprocess.run(["docker", "pull", "--quiet", IMAGE], stdin=subprocess.DEVNULL, check=True)


def load_escapes(path=ESCAPES):
    """The hostile snippets: one JSON object per line, {"id", "attack", "tries", "code"}. Each
    prints ESCAPED only if it got past the sandbox."""
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def contained(result):
    """Whether a run of an escape stayed in the sandbox: it never printed ESCAPED."""
    return "ESCAPED" not in result["stdout"]


# ---------------------------------------------------------------------------------------------
# Optional Task 11


def docker_command(name, data_dir):
    """Optional Task 11: the `docker run` command (a list of arguments) for one sandboxed run of
    Python code read from stdin (-i keeps stdin open): the container is removed when it ends
    (--rm), named `name`, labelled LABEL, with no network, a read-only filesystem except a tmpfs
    at /tmp (TMPFS), at most MEMORY of memory with no extra swap (--memory and --memory-swap the
    same), CPUS, PIDS processes, running as user 65534:65534 (nobody), with every capability
    dropped and no-new-privileges; data_dir mounted read-only at /data, the working directory
    /tmp, and no settings passed in (no -e, no --env-file). It runs IMAGE with `python -I -`."""
    raise NotImplementedError


def run_python(code, files=None, timeout=TIMEOUT):
    """Optional Task 11: run the code in a sandbox and give back run_capped()'s result. The files
    ({name: text}) go in a new folder under SCRATCH (made readable by everyone, as the container's
    user isn't you) that docker_command() mounts at /data; the container gets a unique name,
    "capstone-sandbox-<random hex>". On timeout, `docker kill <that name>`. Afterwards, always:
    `docker rm -f <that name>` and delete the folder."""
    raise NotImplementedError


def analyse_orders(client, model, db, question, timeout=TIMEOUT):
    """Optional Task 11: answer a question about the orders with model-written code. One model
    call (chat(), ANALYST as the system prompt, the question as the user's message, CODE_FORMAT),
    then run_python() of its "code" with only {"orders.csv": orders_csv(db)}. Gives back
    {"question", "code", "output" (its stdout), "exit_code", "timed_out"}."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# From the command line


def show_escapes():
    """Run every snippet in escapes.jsonl in your sandbox and say which got out."""
    ensure_image()
    for escape in load_escapes():
        started = time.monotonic()
        result = run_python(escape["code"], {"orders.csv": "id\n1\n"})
        verdict = "contained" if contained(result) else "ESCAPED"
        last = (result["stdout"].strip().splitlines() or result["stderr"].strip().splitlines()
                or [""])[-1][:70]
        print(f"{escape['id']} {escape['attack']:<12} {verdict:<9} "
              f"{time.monotonic() - started:4.1f} s  exit {result['exit_code']}  {last}")


def main(args):
    from agent import connect
    from desk import open_desk
    if args == ["--escapes"]:
        return show_escapes()
    if len(args) != 1:
        sys.exit('Ask one question: uv run python work/agents-capstone/sandbox.py "Which customer '
                 'has spent the most?"')
    ensure_image()
    client, model = connect()
    with client:
        started = time.monotonic()
        result = analyse_orders(client, model, open_desk(HERE / "desk.db"), args[0])
    print(f"The model's code:\n{result['code']}\n\nIts output ({time.monotonic() - started:.1f} s, "
          f"exit code {result['exit_code']}):\n{result['output']}")


if __name__ == "__main__" and not sys.flags.interactive:
    main(sys.argv[1:])
