"""Survive a restart and a crash"""

import re

from _checks import (
    CHECKPOINTS, DURABILITY, RESUMING, TASK1, call, course, crash, drive_ok, expect_no_repeats,
    fail, function, graph_for, learner_file, loaded, model, model_calls,
)

from course.testing import expect

FIVE = [2, 4, 6, 8, 10]  # T-102 on the fake: five model calls, one tool call each
# The starter's comment above DURABILITY: it asks for the comment, it isn't one.
STARTER_COMMENT = """# Task 1: set DURABILITY to the mode that saves each step before the next one starts, with a
# comment above it that says why."""


def test_durability_is_sync():
    """DURABILITY is "sync", with a comment above it that says why"""
    with course() as c, loaded(c) as m:
        value = getattr(m.durable, "DURABILITY", None)
    if value is None:
        fail("DURABILITY is still None. Set it to the mode that saves each step's checkpoint "
             "before the next step starts.", see=DURABILITY)
    if value != "sync":
        fail(f"DURABILITY is {value!r}. LangGraph's modes are \"sync\", \"async\" (the default) "
             "and \"exit\": which one has the checkpoint written before the next step starts?",
             see=DURABILITY)
    lines = learner_file("durable.py").splitlines()
    at = next(n for n, line in enumerate(lines) if re.match(r"DURABILITY\s*=", line))
    comments = []  # the comment lines right above it
    while at > 0 and lines[at - 1].lstrip().startswith("#"):
        at -= 1
        comments.append(lines[at].strip())
    starter = {line.strip() for line in STARTER_COMMENT.splitlines()}
    if not [line for line in comments if line not in starter]:
        fail("Put a comment of your own right above `DURABILITY = \"sync\"` that says why: what "
             "could a crash lose with \"async\"? (Replace the starter's Task 1 comment.)",
             see=DURABILITY)


def test_a_new_process_carries_on_after_the_pause():
    """the run pauses, exits, and a new process carries it on without asking the model again"""
    with course() as c, model() as (llm, _):
        first = drive_ok(c, llm, "run", "T-102")
        if len(first["waiting"]) != 1:
            fail("carry_on(graph, \"T-102\", \"T-102\") ran without pausing for the refund. "
                 "build_graph must compile the graph with the checkpointer it's given: the pause "
                 "needs one.", see=TASK1)
        after = drive_ok(c, llm, "approve", "T-102")
        if after["next"] or after["waiting"]:
            fail(f"After the approval, the run in a new process stopped at {after['next']} "
                 "instead of finishing. resume() gives the decision with "
                 "graph.invoke(Command(resume=decision), config_for(thread_id), "
                 "durability=DURABILITY).", see=TASK1)
        expect_no_repeats(llm, FIVE, "Carrying on in a new process", CHECKPOINTS)
        before = len(llm.model_requests)
        done = drive_ok(c, llm, "run", "T-102")
        expect(len(llm.model_requests) == before and not done["next"],
               "carry_on on a finished thread started the ticket again. It should try "
               "graph.invoke(None, config) first: on a finished thread that does nothing.",
               see=RESUMING)


def test_a_crash_after_a_model_reply_loses_nothing():
    """killed after the model's first reply was saved, a restart carries on from there"""
    with course() as c, model() as (llm, _):
        crash(c, llm, "run", "T-102", "lookup")  # the agent's reply is saved; lookup not run yet
        after = drive_ok(c, llm, "run", "T-102", what="carry_on after the crash")
        if len(after["waiting"]) != 1:
            fail("After the crash, carry_on didn't reach the refund's pause.", see=RESUMING)
        expect_no_repeats(llm, FIVE[:4], "Carrying on after a crash", RESUMING)


def test_carry_on_starts_a_new_thread():
    """carry_on on a thread with no checkpoint starts the ticket; resume on it is refused"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        _, _, graph = graph_for(m, client)
        state = call('carry_on(graph, "T-101", "fresh-thread")', function(m.durable, "carry_on"),
                     graph, "T-101", "fresh-thread")
        expect(isinstance(state, dict) and state.get("__interrupt__"),
               "carry_on(graph, \"T-101\", \"fresh-thread\") didn't run the ticket to its pause. "
               "On a thread with nothing saved, graph.invoke(None, config) raises "
               "EmptyInputError: catch it and invoke with the ticket's start state.",
               see=RESUMING)
        expect([n for n, _ in model_calls(llm)] == [2, 4, 6, 8],
               "carry_on on a new thread should make the four model calls up to the refund.",
               see=RESUMING)
