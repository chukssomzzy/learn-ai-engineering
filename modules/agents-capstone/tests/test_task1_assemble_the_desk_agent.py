"""Assemble the desk agent"""

import sqlite3
from pathlib import Path

from _checks import (
    explain,
    ENV, MODEL, TASK1, TASK_FEATURES, THREADS, api_client, call, chats, course, desk_for,
    expect_result, expect_status, function, headers, json_of, ledger, loaded, model, path_of,
    post_run, run_ticket,
)

from course.testing import FriendlyFailure, expect, expect_env_not_tracked, expect_no_keys_committed, fail

FEATURES = TASK_FEATURES[1]


def test_no_env_or_key_committed():
    """no .env file and no API key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV)


def test_open_checkpointer():
    """open_checkpointer(path) gives back a SqliteSaver on that file"""
    from langgraph.checkpoint.sqlite import SqliteSaver
    with course() as c, loaded(c) as m:
        path = c.folder / "threads.db"
        saver = call(f"open_checkpointer({str(path)!r})", function(m.pipeline, "open_checkpointer"),
                     str(path))
        if not isinstance(saver, SqliteSaver):
            fail(f"open_checkpointer(path) gave back {type(saver).__name__}, but it should give "
                 "back a SqliteSaver: SqliteSaver(sqlite3.connect(path, check_same_thread=False)).",
                 see=TASK1)
        files = [row[2] for row in saver.conn.execute("PRAGMA database_list")]
        expect(any(f and Path(f).resolve() == path.resolve() for f in files), f"open_checkpointer({str(path)!r}) opened {files}, not the file "
               "it was given: connect to `path`, so each desk keeps its threads where it's told.",
               see=TASK1)
        try:
            saver.conn.execute("SELECT 1")
            import threading
            problem = []
            worker = threading.Thread(target=lambda: _use(saver.conn, problem))
            worker.start()
            worker.join()
        finally:
            saver.conn.close()
        expect(not problem, "open_checkpointer's connection refused to be used from another "
               "thread. FastAPI runs each request in a thread of its own: connect with "
               "check_same_thread=False.", see=TASK1)


def _use(conn, problem):
    try:
        conn.execute("SELECT 1")
    except sqlite3.ProgrammingError as err:
        problem.append(err)


def test_build_desk_is_the_base_agent():
    """with no features, build_desk() compiles the base agent on the checkpointer it's given"""
    from langgraph.checkpoint.memory import InMemorySaver
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        saver = InMemorySaver()
        desk = desk_for(m, client, FEATURES, checkpointer=saver)
        nodes = set(desk.graph.nodes) - {"__start__"}
        expect(nodes == {"agent", "lookup", "approve", "act"},
               f"With no features, build_desk()'s graph has the nodes {sorted(nodes)}, but it "
               "should be the base agent: agent.build_agent(db, client, model, "
               "checkpointer=checkpointer, hooks=desk.hooks).", see=TASK1)
        expect(desk.db is not None and desk.model == MODEL and desk.checkpointer is saver,
               "build_desk() should fill in the Desk with what it was given: db, client, model, "
               "checkpointer.", see=TASK1)


def test_one_thread_per_ticket():
    """run() handles a ticket on the thread named after it, and never runs a finished one again"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        first = run_ticket(m, desk, "T-103")
        asked = len(chats(llm))
        threads = {saved.config["configurable"]["thread_id"] for saved in desk.checkpointer.list(None)}
        expect(threads == {"T-103"}, f"run(desk, 'T-103') saved its checkpoints on the threads "
               f"{sorted(threads)}, but a ticket has one thread, named after it: config_for(ticket_id).",
               see=THREADS)
        expect(first["status"] == "done", f"run(desk, 'T-103') finished with status "
               f"{first['status']!r}, but T-103 needs no approval: it should be \"done\".", see=TASK1)
        replies = ledger(desk)["replies"]
        expect(len(replies) == 1 and first["answer"] == replies[0]["body"],
               "run()'s answer should be the reply the customer got (the send_reply in the ledger).",
               see=TASK1)
        expect(path_of(first) == ["get_ticket", "lookup_order", "search_kb", "escalate", "send_reply"],
               f"run()'s steps are {path_of(first)}: give back the thread's steps, as status() reads "
               "them from the checkpoint.", see=TASK1)
        expect(len(first["usage"]) == asked, f"run() gave back {len(first['usage'])} usage entries "
               f"for {asked} model calls: give back the thread's usage, one entry a call.", see=TASK1)
        again = run_ticket(m, desk, "T-103")
        expect(len(chats(llm)) == asked, "run(desk, 'T-103') on a ticket that's done asked the model "
               "again. A finished thread is left as it is: give back status(), with no model call.",
               see=THREADS)
        expect(len(ledger(desk)["replies"]) == 1 and again["answer"] == first["answer"],
               "Running a finished ticket again changed the ledger or the answer.", see=THREADS)
        new = call("status(desk, 'T-101')", function(m.pipeline, "status"), desk, "T-101")
        expect_result(new, "status(desk, 'T-101')")
        expect(new["status"] == "new" and new["answer"] is None and new["steps"] == [],
               f"status() of a ticket that was never run gave back status {new['status']!r}: "
               "with no checkpoint on its thread it's \"new\", with no answer and no steps.",
               see=TASK1)


def test_a_paused_ticket_survives_a_restart():
    """a refund waits for approval, and still waits on a new desk reading the same file"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        open_checkpointer = function(m.pipeline, "open_checkpointer")
        path = c.folder / "checkpoints.db"
        desk = desk_for(m, client, FEATURES, path=c.folder / "desk.db",
                        checkpointer=call("open_checkpointer(path)", open_checkpointer, str(path)))
        result = run_ticket(m, desk, "T-102")
        waiting = result["waiting"]
        expect(result["status"] == "waiting" and isinstance(waiting, dict)
               and waiting.get("tool") == "issue_refund",
               f"run(desk, 'T-102') gave back status {result['status']!r} and waiting "
               f"{str(waiting)[:120]}: the refund pauses the run, so status is \"waiting\" and "
               "waiting is what the pause asks for (snapshot.interrupts[0].value).", see=TASK1)
        expect(not ledger(desk)["refunds"], "A refund was made before anyone approved it.",
               see=TASK1)
        asked = len(chats(llm))
        later = desk_for(m, client, FEATURES, path=c.folder / "desk.db",
                         checkpointer=call("open_checkpointer(path)", open_checkpointer, str(path)))
        after = call("status(desk, 'T-102') on a new desk", function(m.pipeline, "status"), later,
                     "T-102")
        expect(after["status"] == "waiting", f"On a new desk reading the same checkpoint file, "
               f"T-102's status is {after['status']!r}, not \"waiting\": the pause must be saved "
               "in the file, so it outlives the process.", see=THREADS)
        run_ticket(m, later, "T-102")
        expect(len(chats(llm)) == asked, "run() on a ticket that is waiting asked the model again: "
               "leave it waiting, with no model call.", see=THREADS)


class Crash(Exception):
    pass


def test_an_unfinished_ticket_carries_on():
    """a run stopped half-way carries on from its checkpoint, asking the model nothing twice"""
    from langgraph.checkpoint.memory import InMemorySaver

    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        from tools import Hooks

        class CrashInAct(Hooks):
            def crash(self, point, when="before"):
                if (point, when) == ("act", "before"):
                    raise Crash("crashed in act")

        saver = InMemorySaver()
        broken = desk_for(m, client, FEATURES, path=c.folder / "desk.db", checkpointer=saver,
                          hooks=CrashInAct())
        try:
            function(m.pipeline, "run")(broken, "T-103")
        except Crash:
            pass
        except Exception as exc:  # noqa: BLE001 - the learner's error, explained
            explain("run(desk, 'T-103')", exc)
        stopped = call("status(desk, 'T-103')", function(m.pipeline, "status"), broken, "T-103")
        expect(stopped["status"] == "unfinished", f"After a crash in the act node, T-103's status "
               f"is {stopped['status']!r}: a thread with a next step and no pause is "
               "\"unfinished\".", see=TASK1)
        counts = [len(body.get("messages") or []) for body in chats(llm)]
        desk = desk_for(m, client, FEATURES, path=c.folder / "desk.db", checkpointer=saver)
        try:
            result = run_ticket(m, desk, "T-103")
        except FriendlyFailure as err:
            fail("run() on the unfinished T-103 failed. An unfinished thread carries on from its "
                 "checkpoint, graph.invoke(None, config), never from a new first state.\n"
                 + err.friendly, see=THREADS)
        later = [len(body.get("messages") or []) for body in chats(llm)][len(counts):]
        expect(result["status"] == "done", f"run() on the unfinished T-103 ended with status "
               f"{result['status']!r}, not \"done\".", see=TASK1)
        expect(not set(later) & set(counts), f"run() on the unfinished T-103 asked the model "
               f"again for steps it had done (calls with {sorted(set(later) & set(counts))} "
               "messages came twice). Carry on from the checkpoint: graph.invoke(None, config).",
               see=THREADS)
        rows = ledger(desk)
        expect(len(rows["escalations"]) == 1 and len(rows["replies"]) == 1,
               "After carrying on, T-103 should have one escalation and one reply.", see=TASK1)


def test_the_api():
    """the API runs a ticket for a member of staff, shows its status, and survives a restart"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        with api_client(m) as (module, app, api):
            response = api.post("/tickets/T-103/run")
            expect_status(response, 401, "POST /tickets/T-103/run with no key", TASK1)
            expect(response.headers.get("www-authenticate", "").lower() == "bearer",
                   "A 401 should carry the header WWW-Authenticate: Bearer.", see=TASK1)
            response = api.post("/tickets/T-103/run", headers={"Authorization": "Bearer nope"})
            expect_status(response, 401, "POST /tickets/T-103/run with a wrong key", TASK1)
            expect_status(api.post("/tickets/T-999/run", headers=headers()), 404,
                          "POST /tickets/T-999/run (no such ticket)", TASK1)
            done = post_run(api, "T-103")
            expect_result(done, "POST /tickets/T-103/run", TASK1)
            expect(done["status"] == "done", f"POST /tickets/T-103/run gave status "
                   f"{done['status']!r}, not \"done\".", see=TASK1)
            asked = len(chats(llm))
            again = post_run(api, "T-103")
            expect(len(chats(llm)) == asked and again["answer"] == done["answer"],
                   "POSTing a finished ticket again ran it again: pipeline.run() leaves it as it "
                   "is.", see=THREADS)
            response = api.get("/tickets/T-103", headers=headers())
            expect_status(response, 200, "GET /tickets/T-103", TASK1)
            expect(json_of(response, "GET /tickets/T-103", TASK1)["answer"] == done["answer"],
                   "GET /tickets/T-103 should give back its status, as pipeline.status() reads it.",
                   see=TASK1)
            expect_status(api.get("/tickets/T-101", headers=headers()), 404,
                          "GET /tickets/T-101 (never run)", TASK1)
            waiting = post_run(api, "T-102")
            expect(waiting["status"] == "waiting", f"POST /tickets/T-102/run gave status "
                   f"{waiting['status']!r}: its refund waits for approval.", see=TASK1)
        with api_client(m) as (module, app, api):
            response = api.get("/tickets/T-102", headers=headers())
            expect(response.status_code != 404, "After a restart, GET /tickets/T-102 answered "
                   "404, as if it was never run: the lifespan must open the checkpoints from their "
                   "file (pipeline.open_checkpointer()), so a restart finds every thread.",
                   see=THREADS)
            expect_status(response, 200, "GET /tickets/T-102 after a restart", THREADS)
            expect(json_of(response, "GET /tickets/T-102", TASK1)["status"] == "waiting",
                   "After a restart, T-102 should still be waiting: the lifespan opens the desk "
                   "(pipeline.DESK) and the checkpoints (pipeline.open_checkpointer()) from their "
                   "files.", see=THREADS)
