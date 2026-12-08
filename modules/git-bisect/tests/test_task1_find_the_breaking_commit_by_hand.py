"""Find the breaking commit by hand"""

from _bundle import BAD_SHA, SEE_STEPS, bisect_note, hashes_in, read_work, too_short, wrong_commit
from course.testing import expect, fail

OPTIONAL = False

SEE = "lesson.md#task-1-find-the-breaking-commit-by-hand"


def test_bad_commit_txt_names_the_first_bad_commit():
    """work/git-bisect/bad_commit.txt holds the first bad commit's hash"""
    text = read_work("bad_commit.txt")
    if text is None:
        fail(
            "work/git-bisect/bad_commit.txt doesn't exist. Create it (in the editor: right-click the "
            "work/git-bisect folder, New File, name it bad_commit.txt) and put the first bad commit's hash "
            "in it." + bisect_note(),
            see=SEE,
        )
    hashes = hashes_in(text)
    if not hashes:
        if too_short(text):
            fail(
                f"{too_short(text)[0]} in work/git-bisect/bad_commit.txt is too short for a commit hash. "
                "Copy at least the first 7 characters of the hash." + bisect_note(),
                see=SEE,
            )
        fail(
            "work/git-bisect/bad_commit.txt doesn't contain a commit hash yet. Bisect the practice repo "
            "(the steps are in Task 1), and when Git prints `<hash> is the first bad commit`, copy the first "
            "7 characters of that hash into bad_commit.txt. Save the file." + bisect_note(),
            see=SEE,
        )
    expect(
        len(hashes) == 1,
        f"work/git-bisect/bad_commit.txt contains {len(hashes)} different hashes ({', '.join(hashes)}). "
        "Keep only the first bad commit's.",
        see=SEE,
    )
    expect(BAD_SHA.startswith(hashes[0]), wrong_commit(hashes[0]) + bisect_note(), see=SEE_STEPS)

