"""Gradebook stats: lists and loops in depth.

Each task in the lesson's "Your project" section adds one function to this file.
Replace each `raise NotImplementedError` with your own code.
Check your work with:  uv run course check python-lists
"""

# A sample class to try your functions on with `python -i`. The two lists are
# parallel: Linus scored 72, Ada scored 91, and so on. Your functions must work
# for any class, so use their parameters (names, scores), not these two lists.
NAMES = ["Linus", "Ada", "Grace", "Cy", "Bo"]
SCORES = [72, 91, 98, 60, 85]


# Task 1
def average(scores):
    """Return the mean of a list of scores. An empty list has an average of 0.

    average([90, 85]) -> 87.5
    average([72, 91, 98, 60, 85]) -> 81.2
    average([]) -> 0
    """
    raise NotImplementedError


# Task 2
def above_average(names, scores):
    """Return the names of the students who scored more than the class average.

    Keep the class order. Use your average() function inside this one.

    above_average(["Linus", "Ada", "Grace", "Cy", "Bo"], [72, 91, 98, 60, 85])
        -> ["Ada", "Grace", "Bo"]
    """
    raise NotImplementedError


# Task 3
def ranked(names, scores):
    """Return the names in order of score, highest first.

    Every student appears exactly once, even when two scores tie.
    Don't change the names or scores lists you're given.

    ranked(["Linus", "Ada", "Grace", "Cy", "Bo"], [72, 91, 98, 60, 85])
        -> ["Grace", "Ada", "Bo", "Linus", "Cy"]
    """
    raise NotImplementedError


# Task 4
def top_n(names, scores, n):
    """Return the top n students as numbered lines, best first, starting from 1.

    Use your ranked() function inside this one. If n is bigger than the class,
    return everybody.

    top_n(["Linus", "Ada", "Grace", "Cy", "Bo"], [72, 91, 98, 60, 85], 3)
        -> ["1. Grace", "2. Ada", "3. Bo"]
    """
    raise NotImplementedError


# Task 5 (optional)
def standings(names, scores):
    """Return a line for every student, highest first: place, name and (score).

    Students with the same score share a place, and the next place is skipped:
    1, 2, 2, 4. Students who share a place can be in either order.

    standings(["Ada", "Bo", "Cy", "Di"], [91, 98, 91, 70])
        -> ["1. Bo (98)", "2. Cy (91)", "2. Ada (91)", "4. Di (70)"]
    """
    raise NotImplementedError
