"""Share places when scores tie"""

from _checks import NAMES, SCORES, attempt, crashed, fn, fresh, no_return, shown

from course.testing import expect, fail

OPTIONAL = True
SEE = "lesson.md#task-5-share-places-when-scores-tie"
LOOP = "lesson.md#building-a-list-in-a-loop"
NUMBERING = "lesson.md#looping-with-positions-enumerate"

NO_TIES = (NAMES, SCORES)
NO_TIES_LINES = ["1. Grace (98)", "2. Ada (91)", "3. Bo (85)", "4. Linus (72)", "5. Cy (60)"]
# Ada and Bo share 2nd, Linus and Cy share 4th, so Di is 6th.
TIES = (("Linus", "Ada", "Grace", "Cy", "Bo", "Di"), (72, 91, 98, 72, 91, 60))
TIES_LINES = ["1. Grace (98)", "2. Ada (91)", "2. Bo (91)", "4. Cy (72)", "4. Linus (72)", "6. Di (60)"]


def place_of(line):
    """'2. Ada (91)' -> 2, or None if the line doesn't start with a number and a dot."""
    head = line.split(".", 1)[0] if isinstance(line, str) else ""
    return int(head) if head.strip().isdigit() else None


def matches(got, expected):
    """Same lines, in an order where the places never go down (tied students in any order)."""
    if not isinstance(got, list) or sorted(map(str, got)) != sorted(expected):
        return False
    places = [place_of(line) for line in got]
    return None not in places and places == sorted(places)


def standings_of(standings, cls):
    got, exc = attempt(standings, *fresh(cls))
    if exc is not None:
        crashed(standings, cls)
    if got is None:
        no_return(standings, cls)
    return got


def checked_loop(standings):
    """Explain the loop and numbering mistakes first, so every check reports the same problem.

    A return inside the loop keeps only the top line; result = [] inside the loop keeps only
    the bottom one; no score = pair[0] / name = pair[1] in the loop repeats one student (the
    last one from the zip loop); enumerate without start=1 numbers from 0; place = 0 inside
    the loop gives tied students place 0.
    """
    got = standings_of(standings, TIES)
    if not isinstance(got, list) or not all(isinstance(line, str) for line in got):
        return
    expect(
        got != ["1. Grace (98)"],
        f"{shown(standings, TIES)} returned ['1. Grace (98)']: only the first line, so the "
        "function stopped after one pass of the loop. Is your return indented inside the loop? "
        "It belongs after the loop, lined up with for.",
        see=LOOP,
    )
    expect(
        got != ["6. Di (60)"],
        f"{shown(standings, TIES)} returned ['6. Di (60)']: only the LAST line was kept, "
        "because each pass of the loop throws away the lines from before. Is result = [] "
        "indented inside the loop? Move it above the for, lined up with it, so it runs once.",
        see=LOOP,
    )
    expect(
        not (len(got) > 1 and len(set(got)) == 1),
        f"{shown(standings, TIES)} returned {got!r}: every line shows the same student. Inside "
        "the loop, take the two values out of this round's pair first: score = pair[0] and "
        "name = pair[1]. Without them, name and score still hold whatever an earlier loop left "
        "in them (here the last student of the zip loop), so every round uses the same values.",
        see=SEE,
    )
    places = [place_of(line) for line in got]
    expect(
        not (places and places[0] == 0),
        f"{shown(standings, TIES)} returned {got!r}: the places start at 0. Use "
        "enumerate(..., start=1) so the top student is 1st.",
        see=NUMBERING,
    )
    expect(
        0 not in places,
        f"{shown(standings, TIES)} returned {got!r}: a student who ties gets place 0. Is "
        "place = 0 indented inside the loop? Then it's wiped on every pass. Move it above the "
        "for, so a tied student keeps the place of the student before them.",
        see=SEE,
    )


def test_standings_without_ties():
    """standings() lists everybody, highest first, with their score"""
    standings = fn("standings")
    checked_loop(standings)
    got = standings_of(standings, NO_TIES)
    expect(
        matches(got, NO_TIES_LINES),
        f"{shown(standings, NO_TIES)} should return {NO_TIES_LINES!r}, but it returned "
        f"{got!r}.",
        see=SEE,
    )


def test_standings_shared_places():
    """standings() gives tied students the same place: 1, 2, 2, 4"""
    standings = fn("standings")
    checked_loop(standings)
    got = standings_of(standings, TIES)
    places = [place_of(line) for line in got] if isinstance(got, list) else [None]
    places = sorted(places) if None not in places else []
    if places == [1, 2, 3, 4, 5, 6]:
        fail(
            f"{shown(standings, TIES)} returned {got!r}: every student got a new place, but Ada "
            "and Bo both scored 91, so they share 2nd. Give a student a new place "
            "(place = position) only when their score is different from previous, the score "
            "of the student before. Check that previous = None is above the loop (not inside "
            "it) and that previous = score is the last line inside the loop.",
            see=SEE,
        )
    if places == [1, 2, 2, 3, 3, 4]:
        fail(
            f"{shown(standings, TIES)} returned {got!r}: Ada and Bo share 2nd, so Cy and Linus "
            "come 4th, not 3rd: three students are ahead of them. When the score changes, the new place is the student's position in the list: "
            "place = position, not place + 1.",
            see=SEE,
        )
    expect(
        matches(got, TIES_LINES),
        f"{shown(standings, TIES)} should return {TIES_LINES!r} (students who share a place "
        f"can be in either order), but it returned {got!r}.",
        see=SEE,
    )
    three = (("Al", "Bea", "Cal", "Dot", "Eli"), (90, 80, 80, 80, 70))
    got = standings_of(standings, three)
    places = [place_of(line) for line in got] if isinstance(got, list) else []
    if places == [1, 2, 2, 3, 5]:
        fail(
            f"{shown(standings, three)} returned {got!r}: Bea, Cal and Dot all scored 80, so all "
            "three share 2nd: 1, 2, 2, 2, 5. A tied student keeps the place of the student "
            "before them, so when the score is the same as previous, leave place alone (don't "
            "work it out from position).",
            see=SEE,
        )
    three_lines = ["1. Al (90)", "2. Bea (80)", "2. Cal (80)", "2. Dot (80)", "5. Eli (70)"]
    expect(
        matches(got, three_lines),
        f"{shown(standings, three)} should return {three_lines!r} (students who share a place "
        f"can be in either order), but it returned {got!r}.",
        see=SEE,
    )
    example = (("Ada", "Bo", "Cy", "Di"), (91, 98, 91, 70))
    got = standings_of(standings, example)
    expected = ["1. Bo (98)", "2. Cy (91)", "2. Ada (91)", "4. Di (70)"]
    expect(
        matches(got, expected),
        f"{shown(standings, example)} should return {expected!r}, but it returned {got!r}.",
        see=SEE,
    )
