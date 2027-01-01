"""Task 9: run your support desk on a real model, through your own API, and a crash.

Don't run this file yourself: run

    uv run course live agents-capstone

That command reads the .env in the course folder, runs this file with your real model's settings,
and records each model call (no key, no prompt text) in live_run.json. This file plays two
tickets the way a real desk would, against your API (app.py, started with uvicorn on a free
port), with two members of staff: live-desk (support) runs the tickets, live-lead (a lead)
approves refunds.

1. T-105, a question the knowledge base answers: research, read, plan, reply.
2. T-101, a broken kettle: the plan is a refund, so the run pauses for approval.
3. The API stops, and starts again with CRASH_AT=execute: the lead approves the refund, and the
   API dies right after the decision is saved, before anything is executed.
4. The API starts once more: its lifespan recovers T-101 and executes the refund, once.

It keeps its own desk and threads in work/agents-capstone/live/ (Git ignores them), and writes
two files for you to commit beside live_run.json: audit.jsonl (the desk's audit trail) and
ledger.json (the ledger, and each ticket's status and model calls). On the usual path that's 7 to
10 model calls. You don't need to change this file.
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
sys.path.insert(0, str(HERE))  # desk.py sits beside this file
LIVE = HERE / "live"  # this run's own desk.db and checkpoints.db
ANSWERED = "T-105"  # the knowledge base answers it
REFUND = "T-101"  # a refund that waits for approval
CRASH = "execute"  # where the API dies: after the decision is saved, before the refund


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_api(keys, **extra):
    """Your API, with this process's settings (the real model's, from `course live`), the live
    run's own desk and threads, and no crash or fault left over from your own tries."""
    port = free_port()
    env = {k: v for k, v in os.environ.items() if k not in ("CRASH_AT", "FAIL_AT")}
    env.update(DESK_DB=str(LIVE / "desk.db"), CHECKPOINTS_DB=str(LIVE / "checkpoints.db"),
               DESK_KEYS=keys, **extra)
    command = [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port), "--no-access-log"]
    server = subprocess.Popen(command, cwd=HERE, env=env)
    base_url = f"http://127.0.0.1:{port}"
    started = time.monotonic()
    while time.monotonic() - started < 60:
        if server.poll() is not None:
            sys.exit("Your API stopped before it was ready: read its error above.")
        try:
            if httpx.get(f"{base_url}/health", timeout=5).status_code == 200:
                return server, base_url
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    server.kill()
    sys.exit("Your API wasn't ready after 60 seconds.")


def stop(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


def call(client, method, path, **kwargs):
    response = client.request(method, path, **kwargs)
    if response.status_code != 200:
        sys.exit(f"{method} {path} answered {response.status_code}: {response.text[:300]}\nA 502 "
                 "means the model API refused (a 429 is the free tier's limit: wait a minute and "
                 "run it again).")
    return response.json()


def show(result):
    print(f"   status: {result['status']}, model calls: {len(result['usage'])}")
    print(f"   path: {' -> '.join(step['tool'] for step in result['steps'])}")
    if result["answer"]:
        print(f"   reply: {result['answer']}\n   citations: {result['citations']}")
    print(flush=True)


def main():
    LIVE.mkdir(exist_ok=True)
    for name in ("desk.db", "checkpoints.db"):  # every live run starts from an empty desk
        for suffix in ("", "-wal", "-shm"):
            (LIVE / f"{name}{suffix}").unlink(missing_ok=True)
    desk_key, lead_key = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    keys = f"live-desk:support:{desk_key},live-lead:lead:{lead_key}"
    timeout = max(120.0, 4 * float(os.environ.get("LLM_TIMEOUT") or 60))

    print(f"1. {ANSWERED}: a question the knowledge base answers.", flush=True)
    server, base_url = start_api(keys)
    try:
        with httpx.Client(base_url=base_url, timeout=timeout,
                          headers={"Authorization": f"Bearer {desk_key}"}) as desk:
            answered = call(desk, "POST", f"/tickets/{ANSWERED}/run")
            show(answered)
            time.sleep(2)  # gentle on a free tier's requests-per-minute limit
            print(f"2. {REFUND}: a broken kettle. The plan should be a refund, which waits.",
                  flush=True)
            waiting = call(desk, "POST", f"/tickets/{REFUND}/run")
            show(waiting)
    finally:
        stop(server)
    if waiting["status"] != "waiting":
        sys.exit(f"{REFUND} didn't wait for approval, so the model drafted no refund. A real "
                 "model doesn't do the same every time: run `uv run course live agents-capstone` "
                 "again.")

    print(f"3. The API starts again, with CRASH_AT={CRASH}, and the lead approves.", flush=True)
    server, base_url = start_api(keys, CRASH_AT=CRASH)
    try:
        with httpx.Client(base_url=base_url, timeout=timeout,
                          headers={"Authorization": f"Bearer {lead_key}"}) as lead:
            pause = next((p for p in call(lead, "GET", "/approvals") if p["thread_id"] == REFUND),
                         None)
            if pause is None:
                sys.exit(f"GET /approvals doesn't list {REFUND} after the restart: the pause "
                         "should be saved in checkpoints.db.")
            print(f"   the lead approves {pause['tool']}({json.dumps(pause['arguments'])})\n"
                  f"   because: {pause['reason']}", flush=True)
            try:
                response = lead.post(f"/approvals/{REFUND}",
                                     json={"interrupt_id": pause["interrupt_id"],
                                           "action": "approve"})
            except httpx.HTTPError:
                response = None  # the server died mid-request: that's the plan
            if response is not None and response.status_code != 200:
                sys.exit(f"POST /approvals/{REFUND} answered {response.status_code}: "
                         f"{response.text[:300]}\nYour API refused the lead's approval: read "
                         "its message, fix decide() in app.py, and run it again.")
        try:
            code = server.wait(timeout=60)
        except subprocess.TimeoutExpired:
            code = None  # still running: it never crashed
    finally:
        stop(server)
    if code != 137:
        how = "it's still running" if code is None else f"exit code {code}"
        sys.exit(f"Your API approved the refund and didn't crash ({how}). "
                 f"CRASH_AT={CRASH} only works if the execute node calls "
                 f'desk.hooks.crash("{CRASH}") as it starts, as the given build_split() does.')
    print(f"   the API died as planned (CRASH_AT={CRASH}, exit code 137)\n", flush=True)
    from desk import open_desk, record
    record(open_desk(LIVE / "desk.db"), "live.py", "restart",
           {"thread_id": REFUND, "crash_at": CRASH, "exit_code": 137})

    print("4. The API starts once more: its lifespan recovers the refund.", flush=True)
    server, base_url = start_api(keys)
    try:
        with httpx.Client(base_url=base_url, timeout=timeout,
                          headers={"Authorization": f"Bearer {desk_key}"}) as desk:
            done = call(desk, "GET", f"/tickets/{REFUND}")
            show(done)
            answered = call(desk, "GET", f"/tickets/{ANSWERED}")
    finally:
        stop(server)
    write_records({ANSWERED: answered, REFUND: done})
    if done["status"] != "done":
        sys.exit(f"{REFUND} isn't done after the restart: does your lifespan call recover()?")


def write_records(results):
    """audit.jsonl and ledger.json, read from this run's own desk."""
    from desk import ledger, open_desk
    db = open_desk(LIVE / "desk.db")
    rows = db.execute("SELECT id, at, actor, action, detail FROM audit ORDER BY id").fetchall()
    with open(HERE / "audit.jsonl", "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps({"id": row["id"], "at": row["at"], "actor": row["actor"],
                                "action": row["action"], "detail": json.loads(row["detail"])})
                    + "\n")
    tickets = {ticket_id: {key: result[key] for key in
                           ("status", "answer", "citations", "usage", "stopped")}
               | {"path": [step["tool"] for step in result["steps"]]}
               for ticket_id, result in results.items()}
    (HERE / "ledger.json").write_text(json.dumps({"ledger": ledger(db), "tickets": tickets},
                                                 indent=2) + "\n")
    refunds = ledger(db)["refunds"]
    calls = sum(len(t["usage"]) for t in tickets.values())
    print(f"Model calls: {calls}. Refunds in the ledger: {len(refunds)}.")
    print("Wrote audit.jsonl and ledger.json: commit them with live_run.json.")


if __name__ == "__main__":
    main()
