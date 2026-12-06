"""Combine two edits into one line"""

from _bundle import (
    COMBINED,
    FRY_ADA,
    SIMMER_BO,
    TASK4,
    answer,  # noqa: F401 - pytest fixture
    bullet_list,
    check_merge_commit,
    check_merged_and_clean,
    fix_message,
    part,
)
from course.testing import expect, fail

OPTIONAL = True

SEE = "lesson.md#task-4-combine-two-edits-into-one-line"


def test_timings_is_merged(answer):
    """main has a merge commit that joins the `timings` branch"""
    check_merge_commit(answer, TASK4)


def test_method_has_both_timings(answer):
    """"Method" is one sentence with both cooks' timings"""
    check_merged_and_clean(answer, TASK4)
    got = part(answer, "chilli.md", "## Method")
    if got == [FRY_ADA] or got == [SIMMER_BO]:
        lost = "the 30-minute simmer (Bo's edit)" if got == [FRY_ADA] else "the 5-minute fry (Ada's edit)"
        fail(fix_message(
            answer, TASK4,
            f"\"## Method\" in chilli.md kept one cook's sentence, so {lost} is lost. Neither side is "
            "right on its own here: write one sentence that has both timings.",
            "chilli.md",
        ), see=SEE)
    if FRY_ADA in got and SIMMER_BO in got:
        fail(fix_message(
            answer, TASK4,
            "\"## Method\" in chilli.md keeps both sentences, so the recipe says everything twice. "
            "Replace them with one sentence that has both timings.",
            "chilli.md",
        ), see=SEE)
    expect(
        got == [COMBINED],
        fix_message(
            answer, TASK4,
            f"\"## Method\" in chilli.md should be exactly this one line:\n  {COMBINED}\n"
            f"Your bundle has:\n{bullet_list(got)}",
            "chilli.md",
        ),
        see=SEE,
    )
