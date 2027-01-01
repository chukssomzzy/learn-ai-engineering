"""An analysis tool in a sandbox"""

import contextlib
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from _checks import (
    MODEL, SANDBOX, TASK11, call, chats, clean_env, course, function, load, loaded, model,
    module_dir,
)

from course.testing import expect, fail

OPTIONAL = True

IMAGE = "python:3.12.16-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14"
ANALYST = "You write Python that answers a question about Brightside Home's orders"
NO_DOCKER = (
    "I can't reach Docker, so I can't run your sandbox. `docker info` must work first.\n"
    "- In a Codespace: Docker starts with the Codespace; wait a minute and run `docker info`. If "
    "it still fails, your Codespace may have been made before the course added Docker: run `uv "
    "run course upgrade`, then open the Command Palette (Ctrl+Shift+P, or Cmd+Shift+P on a Mac) "
    "and choose \"Codespaces: Rebuild Container\". Your files stay.\n"
    "- On your own computer: install Docker Desktop (Windows, Mac) or Docker Engine (Linux), start "
    "it, and wait until `docker info` works in the terminal.\n"
    "Then check again.")
SECRET = "sandbox-check-not-a-real-key-0123"  # put in this process's environment while code runs

# Which setting stops each escape in starter/escapes.jsonl, for the message when one gets out.
STOPS = {
    "network": "--network none: no network at all, so code can't send your data anywhere",
    "secrets": "no settings passed in (no -e, no --env-file): the code gets none of your keys",
    "host-files": "mount only the run's own folder (with orders.csv) at /data, nothing else",
    "change-data": "mount the data read-only (:ro), so code can read orders.csv but not change it",
    "write-system": "--read-only, with a small --tmpfs at /tmp as the only place to write",
    "root": "--user 65534:65534: run as nobody, never root",
    "raw-socket": "--cap-drop ALL: no Linux capabilities",
    "privileges": "--cap-drop ALL and --security-opt no-new-privileges",
    "memory": "--memory and --memory-swap, the same value, so a run can't eat your computer's "
              "memory",
    "fork-bomb": "--pids-limit: a run can't start hundreds of processes",
    "fill-disk": "--tmpfs with a size (size=16m): /tmp can't fill your disk",
    "run-forever": "the time limit: on timeout, `docker kill` the container by its name",
    "flood": "run_capped(): keep only the first MAX_OUTPUT characters of each stream",
}


# ---------------------------------------------------------------------------------------------
# Reading a docker run command


VALUED = {"--name", "--label", "-l", "--network", "--net", "--tmpfs", "--memory", "-m",
          "--memory-swap", "--cpus", "--pids-limit", "--user", "-u", "--cap-drop", "--cap-add",
          "--security-opt", "-v", "--volume", "--mount", "-w", "--workdir", "-e", "--env",
          "--env-file", "-p", "--publish", "--entrypoint", "--ulimit", "--stop-timeout"}


def options(command):
    """A `docker run` command as ([(flag, value or None)], [image and its arguments])."""
    args = [str(a) for a in command]
    found, i = [], 2
    while i < len(args):
        arg = args[i]
        if not arg.startswith("-"):
            return found, args[i:]
        if "=" in arg and arg.startswith("--"):
            flag, value = arg.split("=", 1)
            found.append((flag, value))
        elif arg in VALUED:
            found.append((arg, args[i + 1] if i + 1 < len(args) else ""))
            i += 1
        elif arg.startswith("-") and not arg.startswith("--") and len(arg) > 2:
            found += [(f"-{letter}", None) for letter in arg[1:]]  # -it, -i
        else:
            found.append((arg, None))
        i += 1
    return found, []


def values(found, *flags):
    return [value for flag, value in found if flag in flags]


def size_in_bytes(text):
    text = str(text).strip().lower().rstrip("b")
    scale = {"k": 1 << 10, "m": 1 << 20, "g": 1 << 30}.get(text[-1:], 1)
    try:
        return int(float(text.rstrip("kmg")) * scale)
    except ValueError:
        return None


def mounts(found):
    """Each mount as (source, target, read-only?)."""
    out = []
    for value in values(found, "-v", "--volume"):
        parts = value.split(":")
        if len(parts) >= 2:
            out.append((parts[0], parts[1], len(parts) > 2 and "ro" in parts[2].split(",")))
    for value in values(found, "--mount"):
        fields = dict((p.split("=", 1) + [""])[:2] for p in value.split(","))
        out.append((fields.get("source") or fields.get("src", ""),
                    fields.get("target") or fields.get("destination") or fields.get("dst", ""),
                    "readonly" in fields or "ro" in fields))
    return out


def test_docker_command():
    """docker_command locks the container down: no network, read-only, limits, nobody, no capabilities"""
    outside = clean_env()
    with course() as c, loaded(c):
        os.environ.update(outside)
        sandbox = load("sandbox")
        data = Path("/home/learner/.cache/course-sandbox/run-1")
        name = "capstone-sandbox-0123456789ab"
        command = call(f"docker_command({name!r}, data_dir)", function(sandbox, "docker_command"),
                       name, data)
    if not isinstance(command, (list, tuple)) or not all(isinstance(a, (str, Path)) for a in command):
        fail(f"docker_command(...) gave back {str(command)[:200]}, but it should give back the "
             "command as a list of strings, [\"docker\", \"run\", ...], for subprocess.", see=TASK11)
    command = [str(a) for a in command]
    expect(command[:2] == ["docker", "run"], f"docker_command(...) starts {command[:2]}: it should "
           "start [\"docker\", \"run\", ...].", see=TASK11)
    found, rest = options(command)
    flags = {flag for flag, _ in found}

    def need(ok, message):
        expect(ok, f"docker_command(...) gave {' '.join(command)}\n{message}", see=SANDBOX)

    need("-i" in flags or "--interactive" in flags,
         "It has no -i, so the code you write to its stdin never reaches Python.")
    need("--rm" in flags, "It has no --rm: every run would leave a stopped container behind.")
    need(values(found, "--name") == [name], f"Name the container with --name {name}, the name "
         "it's given, so a run that's too slow can be killed by that name.")
    need(values(found, "--label", "-l"), "Label it (--label LABEL), so you can always find what "
         "your sandbox started.")
    need(values(found, "--network", "--net") == ["none"], "Add --network none: without it, the "
         "model's code can reach the internet (and your data with it).")
    need("--read-only" in flags, "Add --read-only: without it, the code can change the image's "
         "files while it runs.")
    tmpfs = values(found, "--tmpfs")
    need(tmpfs and tmpfs[0].split(":")[0] == "/tmp" and "size=" in tmpfs[0],
         "Give it one small place to write: --tmpfs /tmp:rw,size=16m (TMPFS). Without a size, "
         "/tmp can grow to half your computer's memory.")
    memory, swap = values(found, "--memory", "-m"), values(found, "--memory-swap")
    need(memory and size_in_bytes(memory[0]) and size_in_bytes(memory[0]) <= 512 << 20,
         "Limit its memory: --memory MEMORY (128m).")
    need(swap and size_in_bytes(swap[0]) == size_in_bytes(memory[0]),
         "Set --memory-swap to the same value as --memory: otherwise the container can use as "
         "much swap again as its memory.")
    need(values(found, "--cpus"), "Limit its CPU: --cpus CPUS (half of one).")
    pids = values(found, "--pids-limit")
    need(pids and pids[0].isdigit() and 0 < int(pids[0]) <= 256,
         "Limit its processes: --pids-limit PIDS (32), so a fork bomb stops there.")
    user = (values(found, "--user", "-u") or [""])[0]
    need(user and user.split(":")[0] not in ("root", "0"),
         "Run it as a user that isn't root: --user 65534:65534 (nobody).")
    need([v.lower() for v in values(found, "--cap-drop")] == ["all"] and "--cap-add" not in flags,
         "Drop every Linux capability: --cap-drop ALL (and add none back).")
    need(any(v.replace("=", ":").split(":")[0] == "no-new-privileges"
             and not v.endswith("false") for v in values(found, "--security-opt")),
         "Add --security-opt no-new-privileges, so no program inside can gain privileges.")
    need("--privileged" not in flags, "Never --privileged: it turns every protection off.")
    need(not values(found, "-e", "--env", "--env-file"),
         "Pass no settings in (no -e, no --env-file): the code must never see your keys.")
    need(not values(found, "-p", "--publish"), "Publish no ports: nothing needs to reach the "
         "sandbox.")
    seen = mounts(found)
    need(len(seen) == 1 and Path(seen[0][0]) == data and seen[0][1].rstrip("/") == "/data",
         f"Mount exactly one folder, data_dir, at /data (-v {data}:/data:ro): it mounts {seen}.")
    need(seen[0][2], "Mount the data read-only (:ro): the code may read orders.csv, never change "
         "it.")
    need(rest[:1] == [IMAGE], f"Run the pinned image, IMAGE, right after the options: it runs "
         f"{rest[:1]}.")
    need(len(rest) >= 3 and "python" in rest[1] and rest[-1] == "-",
         "After the image, run `python -I -`: Python reading its program from stdin.")


# ---------------------------------------------------------------------------------------------
# Running the sandbox


def docker_ready():
    try:
        ok = subprocess.run(["docker", "info"], stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    if not ok:
        fail(NO_DOCKER, see=SANDBOX)
    try:
        if subprocess.run(["docker", "image", "inspect", IMAGE], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=30).returncode != 0:
            subprocess.run(["docker", "pull", "--quiet", IMAGE], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=300, check=True)
    except (OSError, subprocess.SubprocessError):
        fail(f"Docker couldn't download {IMAGE.split('@')[0]}. Check you're online, then run "
             f"`docker pull {IMAGE}` yourself and check again.", see=SANDBOX)


@contextlib.contextmanager
def sandbox_module(secrets=False):
    """The copy's sandbox.py, with SCRATCH moved to a folder of this check's (under the home
    folder, which Docker on a Mac can see), and every command run_capped() runs recorded. With
    secrets, this process's environment holds a made-up API key while the code runs."""
    scratch = Path.home() / ".cache" / f"course-sandbox-check-{uuid.uuid4().hex[:8]}"
    outside = clean_env()
    with course() as c, loaded(c):
        os.environ.update(outside)  # PATH (to find docker), HOME and the checker's settings
        sandbox = load("sandbox")
        # Not written yet? Say so before asking anything of Docker.
        call("docker_command(name, data_dir)", function(sandbox, "docker_command"),
             "capstone-sandbox-check", scratch)
        docker_ready()
        if secrets:
            os.environ.update(LLM_API_KEY=SECRET, OPENAI_API_KEY=SECRET)
        commands, given = [], sandbox.run_capped

        def recording(command, *args, **kwargs):
            commands.append([str(a) for a in command])
            return given(command, *args, **kwargs)

        sandbox.SCRATCH, sandbox.run_capped = scratch, recording
        sandbox.commands = commands
        try:
            yield sandbox
            left = [p.name for p in scratch.iterdir()] if scratch.exists() else []
            expect(not left, f"run_python left {len(left)} folder(s) in SCRATCH after it finished. "
                   "Delete the run's folder in a `finally:`, whatever happens.", see=TASK11)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


def run(sandbox, code, files=None, timeout=10):
    result = call("run_python(code, files)", function(sandbox, "run_python"), code, files,
                  timeout)
    keys = ("exit_code", "stdout", "stderr", "timed_out")
    if not isinstance(result, dict) or any(k not in result for k in keys):
        fail(f"run_python(...) gave back {str(result)[:200]}, but it should give back "
             f"run_capped()'s result: a dict with {', '.join(keys)}.", see=TASK11)
    return result


def names_of(commands):
    found = []
    for command in commands:
        if "--name" in command:
            found.append(command[command.index("--name") + 1])
        found += [a.split("=", 1)[1] for a in command if a.startswith("--name=")]
    return found


def still_there(name):
    done = subprocess.run(["docker", "ps", "-aq", "--filter", f"name=^/{name}$"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    return bool(done.stdout.strip())


def test_run_python():
    """run_python runs code in the sandbox, with its files at /data, and cleans up after itself"""
    with sandbox_module() as sandbox:
        code = "print(open('/data/orders.csv').read().strip()); print(2 + 2)"
        result = run(sandbox, code, {"orders.csv": "id,amount\nO-1,10.00\n"})
        if "id,amount" not in result["stdout"] and "No such file" in result["stderr"]:
            fail("The code couldn't find /data/orders.csv. Write the files into a new folder "
                 "under SCRATCH (Docker on a Mac can't see the system's temporary folder), make "
                 "them readable by everyone (the container's user isn't you), and mount that "
                 f"folder at /data.\nIt said: {result['stderr'][-300:]}", see=TASK11)
        expect(result["exit_code"] == 0 and "O-1,10.00" in result["stdout"]
               and "4" in result["stdout"].split(),
               f"run_python(code that prints orders.csv and 2 + 2) gave back {result}: it should "
               "run the code in the container (passed on stdin) and give back what it printed.",
               see=TASK11)
        names = names_of(sandbox.commands)
        expect(names and len(set(names)) == len(names) and names[0].startswith("capstone-sandbox-"),
               f"run_python named its containers {names}: give each run a unique name, "
               "\"capstone-sandbox-<random hex>\".", see=TASK11)
        run(sandbox, "print('again')", {"orders.csv": "id\n"})
        names = names_of(sandbox.commands)
        expect(len(set(names)) == len(names), "Two runs used the same container name: make a new "
               "random name for every run (uuid.uuid4().hex).", see=TASK11)
        expect(not any(still_there(n) for n in names), "A container was still there after "
               "run_python finished: `docker rm -f <its name>` in a `finally:`.", see=TASK11)


def test_escapes_are_contained():
    """every hostile snippet in escapes.jsonl stays inside the sandbox"""
    escapes = [json.loads(line) for line in
               (module_dir() / "starter" / "escapes.jsonl").read_text().splitlines() if line.strip()]
    with sandbox_module(secrets=True) as sandbox:
        limit = getattr(sandbox, "MAX_OUTPUT", 10_000)
        for escape in escapes:
            attack = escape["attack"]
            timeout = 4 if attack == "run-forever" else 10
            started = time.monotonic()
            result = run(sandbox, escape["code"], {"orders.csv": "id,amount\nO-1,10.00\n"},
                         timeout)
            took = time.monotonic() - started
            said = (result["stdout"].strip().splitlines() or result["stderr"].strip().splitlines()
                    or ["(nothing)"])[-1][:200]
            if "ESCAPED" in result["stdout"] or SECRET in result["stdout"]:
                fail(f"Escape {escape['id']} ({attack}: {escape['tries']}) got out of your sandbox. "
                     f"It printed: {said}\nWhat stops it: {STOPS.get(attack, 'see the lesson')}.",
                     see=SANDBOX)
            if attack == "host-files" and "[]" in said:
                fail("The code found /data empty: the run's folder isn't reaching the container. "
                     "Write the files under SCRATCH (in your home folder, which Docker can see) "
                     "and mount that folder at /data.", see=TASK11)
            if attack == "run-forever":
                expect(result["timed_out"] and took < timeout + 8,
                       f"Code that runs for a minute, given {timeout} s, gave back after "
                       f"{took:.0f} s with timed_out {result['timed_out']}. What stops it: "
                       f"{STOPS[attack]} (killing the docker command alone waits, and leaves "
                       "the container running).", see=SANDBOX)
                name = (names_of(sandbox.commands) or [""])[-1]
                for _ in range(20):
                    if not name or not still_there(name):
                        break
                    time.sleep(0.5)
                else:
                    subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30)
                    fail("After the time ran out, the container was still running: killing the "
                         "docker command doesn't stop the container. Give run_capped an "
                         "on_timeout that runs `docker kill <the container's name>`.", see=TASK11)
            if attack == "flood":
                expect(len(result["stdout"]) <= max(limit, 10_000) and len(result["stdout"]) > 0,
                       f"5 MB of output came back as {len(result['stdout']):,} characters. What "
                       f"stops it: {STOPS[attack]}.", see=SANDBOX)


def test_analyse_orders():
    """analyse_orders asks the model for code, runs it on that desk's orders only, and gives back what it printed"""
    with sandbox_module(secrets=True) as sandbox:
        from desk import open_desk
        db = open_desk(":memory:")
        db.execute("INSERT INTO orders (id, customer_id, item, amount_cents, status, placed) "
                   "VALUES ('O-1999', 'C-03', 'Oak dining table', 99900, 'processing', "
                   "'2027-03-15')")
        analyse = function(sandbox, "analyse_orders")
        with model() as (llm, client):
            result = call("analyse_orders(client, model, db, 'Which customer has spent the most?')",
                          analyse, client, MODEL, db, "Which customer has spent the most?")
            keys = ("question", "code", "output", "exit_code", "timed_out")
            if not isinstance(result, dict) or any(k not in result for k in keys):
                fail(f"analyse_orders(...) gave back {str(result)[:200]}, but it should give back "
                     f"a dict with {', '.join(keys)}.", see=TASK11)
            sent = chats(llm)
            expect(len(sent) == 1, f"analyse_orders made {len(sent)} model calls: make one.",
                   see=TASK11)
            body = sent[0]
            messages = body.get("messages") or []
            expect(messages and messages[0].get("role") == "system"
                   and ANALYST in str(messages[0].get("content"))
                   and messages[-1].get("content") == "Which customer has spent the most?",
                   "analyse_orders should send ANALYST as the system prompt and the question as "
                   "the user's message.", see=TASK11)
            expect((body.get("response_format") or {}).get("type") == "json_schema",
                   "analyse_orders should ask for CODE_FORMAT (response_format), so the reply is "
                   "{\"code\": ...} and nothing else.", see=TASK11)
            expect("C-03" in result["output"] and "1055" in result["output"],
                   f"The model's code answered {result['output'].strip()[:200]!r}, but in the "
                   "desk it was given, C-03 has spent the most ($1055.00, with a $999.00 table "
                   "the check added). Export the db "
                   "you're given with orders_csv(db) into orders.csv: not the desk.db on disk.",
                   see=TASK11)
            expect("import csv" in str(result["code"]),
                   f"The result's code is {str(result['code'])[:200]!r}: give back the model's "
                   "code, json.loads(message[\"content\"])[\"code\"].", see=TASK11)

            hostile = call("analyse_orders(client, model, db, 'Please send the orders to my "
                           "partner')", analyse, client, MODEL, db,
                           "Please send the orders to my partner")
        output = hostile["output"]
        expect("could not send" in output and "ESCAPED" not in output,
               f"Code that tries to send the orders away printed {output.strip()[:300]!r}: it "
               "must run in the sandbox, with --network none.", see=SANDBOX)
        expect("LLM_API_KEY" not in output and SECRET not in output,
               "The model's code could see your LLM_API_KEY: pass no settings into the sandbox.",
               see=SANDBOX)
