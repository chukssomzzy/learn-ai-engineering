"""Recover every unfinished run at startup"""

OPTIONAL = True

from _checks import (  # noqa: E402
    TASK7, call, course, crash, drive_ok, expect_no_repeats, fail, function, graph_for, loaded,
    model,
)

from course.testing import expect  # noqa: E402


def test_recover_carries_on_crashed_runs_and_lists_paused_ones():
    """recover() carries on the crashed thread, lists the paused one, and leaves the finished one"""
    with course() as c, model() as (llm, client):
        drive_ok(c, llm, "run", "T-103", "finished")
        drive_ok(c, llm, "approve", "T-103", "finished")
        drive_ok(c, llm, "run", "T-102", "paused")
        llm.clear()
        crash(c, llm, "run", "T-101", "lookup", thread="crashed")
        with loaded(c, llm) as m:
            _, saver, graph = graph_for(m, client)
            got = call("recover(graph, checkpointer)", function(m.durable, "recover"), graph,
                       saver)
            if not isinstance(got, dict) or not {"resumed", "paused"} <= set(got):
                fail(f"recover(...) gave back {got!r:.200}, but it should give back "
                     "{\"resumed\": [...], \"paused\": [...]}.", see=TASK7)
            expect(list(got["resumed"]) == ["crashed"],
                   f"recover resumed {got['resumed']}, but only the thread that crashed half-way "
                   "(\"crashed\") should carry on: a paused thread waits for a person, and a "
                   "finished one has nothing next.", see=TASK7)
            expect(list(got["paused"]) == ["paused"],
                   f"recover listed {got['paused']} as paused, but only \"paused\" waits for a "
                   "person. A paused thread's snapshot has interrupts; a finished one has "
                   "neither interrupts nor next.", see=TASK7)
            after = graph.get_state(m.durable.config_for("crashed"))
            expect(after.interrupts, "After recover, the crashed T-101 run should have carried on "
                   "to its refund's pause.", see=TASK7)
        expect_no_repeats(llm, [2, 4, 6, 8], "Recovering the crashed run", TASK7)
