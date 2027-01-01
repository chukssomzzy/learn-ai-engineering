"""Task 6: run it on a real model, through a crash.

Don't run this file yourself: run

    uv run course live agents-durable

That command reads the .env in the course folder, runs this file with your real model's
settings, and records each model call (no key, no prompt text) in live_run.json. This file
plays one refund ticket, T-101, the way a real desk would:

1. the agent runs in its own process until the refund waits for approval, and that process ends;
2. your approvals API starts (uvicorn, on a free port) with CRASH_AT=after_refund_key, and a
   scripted reviewer approves the refund: the API dies half-way, after your decide node saved
   the refund's key and before the refund is made;
3. the agent carries on in a new process, from its last checkpoint; if anything else waits for a
   person, the API (started again, without the crash) approves it.

It keeps its own desk and checkpoints in work/agents-durable/live/ (Git ignores them), and
writes two files for you to commit beside live_run.json: history.json (the thread's checkpoints
and each model call's usage) and audit.jsonl (the desk's audit trail). On the usual path that's
5 model calls. You don't need to change this file.
"""

import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # durable.py and the desk's files sit beside this one
LIVE = HERE / "live"  # this run's own desk.db and checkpoints.db
TICKET = "T-101"
THREAD = "live-T-101"
CRASH = "after_refund_key"
MAX_DECISIONS = 4  # the most approvals one run may ask for


def free_port():
    """A port nothing is using: the operating system picks one."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def settings(**extra):
    """This process's settings (the real model's, from `course live`), with the live run's own
    desk and checkpoints, and no crash or fault left over from your own tries."""
    env = {k: v for k, v in os.environ.items() if k not in ("CRASH_AT", "FAIL_AT")}
    return {**env, "DESK_DB": str(LIVE / "desk.db"), "CHECKPOINTS_DB": str(LIVE / "checkpoints.db"),
            **extra}


def run_agent():
    """durable.py, in a process of its own: it starts or carries on the thread, then stops."""
    print(f"$ python durable.py {TICKET} --thread {THREAD}", flush=True)
    done = subprocess.run([sys.executable, "durable.py", TICKET, "--thread", THREAD], cwd=HERE,
                          env=settings())
    if done.returncode != 0:
        sys.exit(f"durable.py stopped with exit code {done.returncode}: read its error above.")


def start_api(port, key, **extra):
    env = settings(APPROVAL_KEYS=f"live-reviewer:lead:{key}", **extra)
    command = [sys.executable, "-m", "uvicorn", "approvals_api:app", "--port", str(port),
               "--no-access-log"]
    return subprocess.Popen(command, cwd=HERE, env=env)


def wait_until_ready(server, client):
    started = time.monotonic()
    while time.monotonic() - started < 60:
        if server.poll() is not None:
            sys.exit("Your approvals API stopped before it was ready: read its error above.")
        try:
            if client.get("/approvals").status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    sys.exit("Your approvals API wasn't ready after 60 seconds.")


def pending(client):
    response = client.get("/approvals")
    if response.status_code != 200:
        sys.exit(f"GET /approvals answered {response.status_code}: {response.text[:300]}")
    return [item for item in response.json() if item.get("thread_id") == THREAD]


def approve(client, item):
    print(f"Reviewer approves {item['tool']}({json.dumps(item['arguments'])})\n"
          f"  because: {item.get('reason')}", flush=True)
    return client.post(f"/approvals/{THREAD}",
                       json={"interrupt_id": item["interrupt_id"], "action": "approve"})


def stop(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


def crash_through_the_api(port, key):
    """Start the API with CRASH_AT set, and approve until a refund is approved: the API should
    die there. Give back True when it did, False when the run ended with no refund asked."""
    server = start_api(port, key, CRASH_AT=CRASH)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=300,
                          headers={"Authorization": f"Bearer {key}"}) as client:
            wait_until_ready(server, client)
            for _ in range(MAX_DECISIONS):
                waiting = pending(client)
                if not waiting:
                    return False
                item = waiting[0]
                try:
                    response = approve(client, item)
                except httpx.HTTPError:
                    response = None  # the server died mid-request
                if response is not None and response.status_code != 200:
                    sys.exit(f"POST /approvals/{THREAD} answered {response.status_code}: "
                             f"{response.text[:300]}")
                if item["tool"] == "issue_refund":
                    code = server.wait(timeout=30)
                    if code != 137:
                        sys.exit(f"Your API approved the refund and didn't crash (exit code "
                                 f"{code}). CRASH_AT={CRASH} only works if your act node calls "
                                 f"hooks.crash(\"{CRASH}\") just before it runs a refund.")
                    print(f"The API died as planned (CRASH_AT={CRASH}, exit code 137).\n",
                          flush=True)
                    return True
            sys.exit(f"More than {MAX_DECISIONS} approvals in one run: stopping.")
    finally:
        stop(server)


def approve_the_rest(port, key):
    server = start_api(port, key)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=300,
                          headers={"Authorization": f"Bearer {key}"}) as client:
            wait_until_ready(server, client)
            for _ in range(MAX_DECISIONS):
                waiting = pending(client)
                if not waiting:
                    return
                response = approve(client, waiting[0])
                if response.status_code != 200:
                    sys.exit(f"POST /approvals/{THREAD} answered {response.status_code}: "
                             f"{response.text[:300]}")
            sys.exit(f"More than {MAX_DECISIONS} approvals in one run: stopping.")
    finally:
        stop(server)


def note_restart():
    """An audit row for the restart: who brought the run back, and why."""
    from desk import open_desk, record
    record(open_desk(LIVE / "desk.db"), "live.py", "restart",
           {"thread_id": THREAD, "crash_at": CRASH, "exit_code": 137})


def write_records(crash_code):
    """history.json and audit.jsonl, read from this run's own files."""
    os.environ.update(DESK_DB=str(LIVE / "desk.db"), CHECKPOINTS_DB=str(LIVE / "checkpoints.db"))
    import durable
    from agent import connect, outcome
    from desk import open_desk
    db = open_desk(durable.DESK)
    client, model = connect()
    with client:  # no model call: the graph only reads its checkpoints
        graph = durable.build_graph(db, client, model, checkpointer=durable.open_checkpointer())
        config = durable.config_for(THREAD)
        final = graph.get_state(config)
        history = [{"checkpoint_id": s.config["configurable"]["checkpoint_id"],
                    "created_at": s.created_at, "step": s.metadata.get("step"),
                    "source": s.metadata.get("source"), "next": list(s.next),
                    "calls": s.values.get("calls"), "waiting": len(s.interrupts)}
                   for s in reversed(list(graph.get_state_history(config)))]
    values = final.values
    (HERE / "history.json").write_text(json.dumps({
        "ticket_id": TICKET, "thread_id": THREAD, "crash": {"at": CRASH, "exit_code": crash_code},
        "finished": not final.next, "answer": outcome(values)["answer"] if values else None,
        "usage": values.get("usage", []), "checkpoints": history}, indent=2) + "\n")
    rows = db.execute("SELECT id, at, actor, action, detail FROM audit ORDER BY id").fetchall()
    with open(HERE / "audit.jsonl", "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps({"id": row["id"], "at": row["at"], "actor": row["actor"],
                                "action": row["action"], "detail": json.loads(row["detail"])})
                    + "\n")
    refunds = [r for r in rows if r["action"] == "issue_refund"]
    print(f"\nModel calls kept in the thread: {len(values.get('usage', []))}. Refunds in the "
          f"ledger: {len(refunds)}. Answer: {outcome(values)['answer'] if values else '-'}")
    print("Wrote history.json and audit.jsonl: commit them with live_run.json.")
    return not final.next


def main():
    LIVE.mkdir(exist_ok=True)
    for name in ("desk.db", "checkpoints.db"):  # every live run starts from an empty desk
        for suffix in ("", "-wal", "-shm"):
            (LIVE / f"{name}{suffix}").unlink(missing_ok=True)
    port, key = free_port(), secrets.token_urlsafe(16)
    print(f"1. The agent runs {TICKET} until it waits for a person.\n", flush=True)
    run_agent()
    print(f"\n2. Your API starts with CRASH_AT={CRASH}, and a reviewer approves.\n", flush=True)
    if not crash_through_the_api(port, key):
        sys.exit("The run ended without asking for a refund, so nothing crashed. A real model "
                 "doesn't do the same every time: run `uv run course live agents-durable` again.")
    note_restart()
    print("3. The agent carries on in a new process, from its last checkpoint.\n", flush=True)
    run_agent()
    approve_the_rest(free_port(), key)
    if not write_records(137):
        sys.exit("The thread isn't finished: read the output above.")


if __name__ == "__main__":
    main()
