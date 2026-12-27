# Finding bugs with git bisect

"It worked last month." Somewhere between then and now, one commit broke
something, and there are 200 commits in between. Reading them all would take
a day. Trying them one by one would take most of one too.

`git bisect` finds that commit for you in about 8 tries. You tell it one
commit where things worked and one where they're broken; it checks out the
commit in the middle and asks you which it is. Each answer throws away half of
the commits that are left. This module shows how to bisect by hand, how to let
Git run your tests at every step on its own, and what to do with the commit it
finds.

## The idea: binary search through history

You've played "guess my number between 1 and 100": you guess 50, hear
"lower", guess 25, hear "higher", and so on. Every guess halves what's left, so
you never need more than 7 guesses.

Bisect plays the same game with commits. Lined up oldest to newest, every
commit before the bug is **good** and every commit from the bug on is **bad**:

```
good  good  good  good  good  BAD  bad  bad  bad  bad
                              ^
                              the first bad commit
```

![A very tall tree at dusk with a long column of lanterns up its trunk, their glass misted so the gardens inside are hidden; only the bottom one, where the garden blooms, and the top one, where it has withered, are clear, and an explorer hoisted on a rope seat straight to the lantern halfway up wipes a circle in its glass to look in, the way bisect tests the middle commit between one known to be good and one known to be bad.](images/straight-to-the-middle.webp)

Each lantern is a commit. Dew has misted the glass, so you can't tell a good
one from a bad one without going up to look, and every look costs a test run.
You only know the two ends: the garden blooms in the bottom lantern and has
withered in the top one, and a pennant marks each. So the explorer doesn't
start at the bottom and work up.

Bisect tests the commit in the middle. If it's good, the bug came later, so
the whole older half is done with. If it's bad, the bug is in that commit or
an older one, so the newer half is done with. Then it does the same with the
half that's left, until one commit remains: the **first bad commit**, the one
that brought the bug in.

Halving means the number of steps grows very slowly:

| Commits to search | Steps (about) |
|---|---|
| 10 | 4 |
| 100 | 7 |
| 1,000 | 10 |
| 1,000,000 | 20 |

That's the base-2 logarithm, log₂(n): how many times you can halve n before
you get down to 1. Twice the commits costs just one more step.

The game only works if the bug stays once it arrives. If a bug comes and goes
(a flaky test), or was fixed and then broke again, bisect can name the wrong
commit. If its answer is a **merge commit**, each line of work it joined was
good on its own, and the bug appeared when they came together. `git show` on
it lists the two commits it joined: look at what each side changed. And if
you only want to know who last changed one line, `git blame` (the commits
module) is quicker.

## Starting a bisect

You need two things: a **bad** commit (usually where you are now, on `main`)
and a **good** commit, any older commit where it worked. A release tag such as
`v1.0` is a good choice, because it was tested before it went out.

```bash
git bisect start          # begin a bisect session
git bisect bad            # the commit I'm on now is bad
git bisect good v1.0      # v1.0 was good (a tag, branch name or hash all work)
```

Git checks out the commit in the middle and tells you how much is left. (Your
Git may also print a line or two starting with `status: waiting for ...` first.
They are only progress notes.) The samples in this lesson come from a made-up
restaurant-bill project, with files `tips.py` and `test_tips.py`. (Your
practice project is a different one, so your hashes and file names will
differ. The Task 1 sample is the real one.)

```
Bisecting: 4 revisions left to test after this (roughly 2 steps)
[e91b3a70c4d82f6a5b1e9c3d7f2a8b4c6e0d5f19] Add the dessert menu
```

The line in brackets is the commit you're on now: its hash and its message.
Your files are now as they were in that commit. `git status` says so:

```
HEAD detached at e91b3a7
You are currently bisecting, started from branch 'main'.
  (use "git bisect reset" to get back to the original branch)
```

`HEAD` is Git's "you are here" marker. Usually it points at a branch such as
`main`, and moves along when you commit. Here it points straight at one old
commit instead: that's a **detached HEAD** ("detached" from any branch). It's
normal during a bisect, because bisect moves you around history. Don't commit
while you're here. `git bisect reset` (see below) takes you back to the branch
and ends the bisect. It is the only command that does both.

Shortcut: `git bisect start <bad> <good>` does all three lines in one, bad
first: `git bisect start main v1.0`.

### Choosing the good commit

A release tag such as `v1.0` is easy: it was tested before it went out. With
no tag, pick one yourself:

1. Scan `git log --oneline` for a commit from before the trouble started, from
   a time you remember it working. Pick one you're sure about. If in doubt,
   go further back: twice the commits cost only one more step.
2. **Test it before you trust it.** Check it out with
   `git switch --detach <hash>` (`--detach` means "this commit, not a branch"),
   and run the tests. If one fails, that commit was already broken: pick an
   older one.
3. Go back with `git switch main`, then start: `git bisect start main <hash>`.

A "good" commit that was never good sends bisect to the wrong answer. A flaky
test (one that fails now and then for no reason) does the same: if a result
looks odd, run the test a second time before you answer.

## Testing each step

At every step, test the commit you're on, then tell Git what you found:

| What you see | Type |
|---|---|
| It works (every test passes) | `git bisect good` |
| It's broken (a test fails) | `git bisect bad` |
| You can't tell (the code doesn't even run) | `git bisect skip` (see [below](#commits-you-cant-test-git-bisect-skip)) |

In a Python project, "test it" usually means running the tests:

```bash
uv run pytest -q test_report.py
```

(That's your practice project's test file. The restaurant project's is
`test_tips.py`.) When a test fails, pytest shows where and why. Read the `E`
lines and the summary at the end. In the restaurant project, a failing test
looks like this:

```
>       assert tip(33.50, 10) == 3.35
E       assert 3 == 3.35
...
FAILED test_tips.py::test_tip - assert 3 == 3.35
1 failed, 5 passed in 0.10s
```

`tip(33.50, 10)` returned `3`, but the test expected `3.35`. A failing test:
this commit is bad. All green (no `failed`, for example `6 passed`): good.
Older commits often have fewer tests, so the number of tests changes from
step to step.

After each answer Git checks out the next commit to test. When there's
nothing left to halve, it prints the answer:

```
3c1f0a9e5d2b7c84f6a1e0d9b3c7a5f2e8d4b6c1 is the first bad commit
commit 3c1f0a9e5d2b7c84f6a1e0d9b3c7a5f2e8d4b6c1
Author: Sam <sam@example.com>
...
```

Newer versions of Git put quotes around the word: `is the first 'bad' commit`.
It means the same thing. Wherever this lesson says `is the first bad commit`,
look for either one.

Two rules keep a bisect honest:

- **Test the same thing at every step.** Run the same test command each time,
  and judge only the bug you're hunting.
- **Don't change files during a bisect.** You're looking at old commits, not
  writing new ones. If a check left a file changed, `git restore .` puts it
  back before the next step. (It throws away every uncommitted change to
  tracked files.)

One wrong answer sends bisect down the wrong half, and it ends up blaming the
wrong commit. If that happens, end the bisect and start again.

## Ending a bisect: git bisect reset

When you have your answer, **always** end the bisect:

```bash
git bisect reset
```

```
Previous HEAD position was 7d2e4b1 Add the opening hours
Switched to branch 'main'
```

This puts you back on the branch you started from, with its files, and throws
away bisect's bookmarks. (When bisect prints its answer, you're still on the
last commit it tested, which is often not the first bad commit.) Until you
run it you're still on an old commit (detached HEAD), so:

- your files are old versions: what you edit is the old code, not today's;
- a branch you make now starts from that old commit, not from `main`;
- the bisect's bookmarks (refs under `refs/bisect/`) stay in the repository,
  and `git status` keeps saying "You are currently bisecting".

Messed up an answer halfway? `git bisect reset` is also how you give up and
start again.

Only `git bisect reset` ends a bisect. `git switch main` moves you onto the
branch, but the bisect keeps running: Git warns "you are switching branch
while bisecting", and `git status` and `git bisect log` still show it. If you
see that warning, run `git bisect reset` now.

## Commits you can't test: git bisect skip

Sometimes bisect lands on a commit you can't test at all. Someone committed a
syntax error and fixed it in the next commit, say. pytest can't even load the
code there:

```
E       def tip(bill, percent)
E                             ^
E   SyntaxError: expected ':'
=========================== short test summary info ============================
ERROR test_tips.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.31s
```

That's not a failing test (`FAILED`), it's an `ERROR`: no test ran. You can't
know whether the bug you're hunting is in this commit, so don't call it good
or bad. Skip it:

```bash
git bisect skip
```

Bisect picks a commit near it to test instead and carries on. The "revisions
left" count may not go down after a skip: the commit is set aside, not ruled
out. A skipped commit only causes trouble if it sits right next to the first
bad commit: then Git can't tell which of them brought the bug in, and says
"There are only 'skip'ped commits left to test" with a list of the candidates.

## Seeing your answers: git bisect log

`git bisect log` prints every step of the current bisect: where you started
and what you answered at each commit.

```
git bisect start
# status: waiting for both good and bad commits
# bad: [5e7d9c1...] Add the opening hours
git bisect bad 5e7d9c1...
# status: waiting for good commit(s), bad commit known
# good: [0a6c3e8...] Release version 1.0
git bisect good 0a6c3e8...
# skip: [2b4f8a0...] Add a service charge
git bisect skip 2b4f8a0...
...
# first bad commit: [3c1f0a9...] Simplify the tip maths
```

Lines starting with `#` say which commit was marked what. (If you start with
the one-line form, `git bisect start main v1.0`, the log begins with the
`# bad:` and `# good:` lines instead, and the exact layout can differ a little
between Git versions.) Use it when you're unsure what you typed, or to show
someone how you found a bug. To keep it, save it to a file **before**
`git bisect reset` (after the reset it only says "We are not bisecting"):

```bash
git bisect log > bisect.txt
```

## Automating it: git bisect run

If a command can tell good from bad, you don't need to type the answers. Give
bisect the command and it runs it at every step, reading its **exit code**:

```bash
git bisect start main v1.0
git bisect run uv run pytest -q test_report.py
```

Every program ends with an exit code, a number its caller can read. 0 means
"all fine"; anything else means something went wrong. In the terminal,
`echo $?` prints the exit code of the last command:

```bash
uv run pytest -q test_report.py
echo $?        # 0 if every test passed, 1 if a test failed
```

Run the command on its own line, not piped into another one (`... | tail`).
After a pipe, `echo $?` shows the last program's code, not pytest's.

`git bisect run` turns the exit code into an answer:

| Exit code | bisect treats the commit as |
|---|---|
| 0 | good |
| 1 to 127, except 125 | bad |
| 125 | can't be tested: skip it |
| 128 to 255 | stops the bisect |

Codes 126 and 127 need a warning. A shell gives 127 when it can't find the
command (a typo, say) and 126 when it can't run it. So when Git sees one of
them, it also runs your command on the good commit, as a check. If the
command fails there too, Git stops with
`bogus exit code 127 for good revision`: your command is broken, not your
commits. Fix the command, run `git bisect reset`, and start again.

With a working command, bisect runs on its own and prints each step. Near the
end you get the same `<hash> is the first bad commit` line as by hand, then
the commit's details, and last `bisect found first bad commit` (older Git:
`bisect run success`). You still end it with `git bisect reset`.

A few things to know:

- **The command runs in every commit bisect checks out.** A test file or
  script that only exists in newer commits is missing in older ones. Keep a
  check script outside the repository, and call it by its path.
- **Check the command first.** Run it once on a bad commit and once on a good
  one, with `echo $?` after each: 1 and 0. A command that fails everywhere
  (a misspelt test file name, say) makes every commit look bad, and bisect
  believes it.
- **pytest has more exit codes than 0 and 1.** 0: every test passed.
  1: a test failed. 2: pytest couldn't load the tests (like the syntax error
  above). There are a few more for other problems. `git bisect run` counts 2
  as bad, so a commit that can't be tested gets blamed: see the next section.

### A check script that skips

When some commits can't be tested, put a small script in between pytest and
bisect. It turns pytest's exit code into the one bisect needs:

```python
"""Tell git bisect run about one commit: 0 = good, 1 = bad, 125 = can't test it."""

import subprocess
import sys

result = subprocess.run([sys.executable, "-m", "pytest", "-q", "test_report.py"])
if result.returncode == 0:
    sys.exit(0)    # every test passed: good
if result.returncode == 1:
    sys.exit(1)    # a test failed: bad
sys.exit(125)      # pytest couldn't run the tests at all: skip this commit
```

`subprocess.run` runs a command from Python and waits for it. Its result's
`returncode` is the command's exit code. `sys.executable` is the Python that's
running the script, so pytest runs with the same Python. `sys.exit(n)` ends
the script with exit code n.

Run it with `uv run python <path to the script>`. Try it by hand first, as
above (`echo $?` should print 1 on a bad commit and 0 on a good one), then let
bisect use it:

```bash
git bisect run uv run python <path to the script>
```

## Reading the first bad commit

Bisect tells you **which** commit; `git show` tells you **what** it did:

```bash
git show 3c1f0a9
```

```
commit 3c1f0a9e5d2b7c84f6a1e0d9b3c7a5f2e8d4b6c1
Author: Sam <sam@example.com>
Date:   Wed Jun 4 15:00:00 2025 +0000

    Simplify the tip maths

diff --git a/tips.py b/tips.py
index 4b8e2f1..a93c7d0 100644
--- a/tips.py
+++ b/tips.py
@@ -3,3 +3,3 @@
 def tip(bill, percent):
     """The tip on a bill, rounded to the penny."""
-    return round(bill * percent / 100, 2)
+    return round(bill * percent / 100)
```

The message says what the author meant to do; the diff shows what they
actually did. Lines starting with `-` were removed, lines starting with `+`
were added, and the others are there for context. Here, "simplify" dropped the
`, 2` that rounds to the penny, so every tip is now rounded to whole pounds.
(If the output fills the screen, use the arrow keys, and press `q` to get
back.)

The first bad commit is often a small, innocent-looking change. Read every
`-` and `+` line, then check your guess: does the change explain the failing
test?

To fix it:

1. Make a branch from `main` for the fix: `git switch -c fix-tip main`.
2. Bring the old behaviour back: put the old lines back or, better, keep the
   new code and fix only what broke. Run the tests until they pass.
3. Commit, and **name the bad commit in the message**:
   `git commit -am "Round tips to the penny again (broken in 3c1f0a9)"`.
   Whoever reads the history later sees what this fixes.

`git revert 3c1f0a9` is another way: it makes a new commit that undoes that
whole commit. It only fits when everything in the bad commit should go.

## Handing in your work: git bundle

The checker can't see your practice repo: it isn't part of your course repo.
So, as in the earlier Git modules, you hand it in as a **bundle**, one file you
can commit. Make it with `--all`, which packs every branch:

```bash
git bundle create ../../work/git-bisect/answer.bundle --all
```

A bundle is a snapshot: if you change the practice repo afterwards, make the
bundle again. And end any bisect first with `git bisect reset`: a bundle made
during a bisect has bisect's bookmarks in it.

## Moving between the two repos

This project happens in a second repository inside your course folder, so
you'll move between folders:

| Command | What it does |
|---|---|
| `pwd` | Prints the folder you're in |
| `cd .scenarios/git-bisect` | Moves into the practice repo (from the course folder) |
| `cd ../..` | Moves up two folders: back to the course folder |
| `cat <file>` | Prints a file, e.g. `cat report.py` |

Git commands act on the repository of the folder you're in. `uv run course ...`
commands only work from the course folder. `uv run pytest` works in both.

## Your project

The report-card toolkit (you wrote its first functions in the Python modules)
is now a small team project. When version 1.0 was tagged, every test passed.
Ten commits later, on `main`, `test_report.py` fails, and nobody noticed when.
You'll find the commit that broke it, by hand and then automatically, and fix
it on a branch. An optional fourth task deals with a commit that can't be
tested at all.

Start the module from the course folder:

```bash
uv run course start git-bisect
```

This creates your files in `work/git-bisect/` and the practice repo in
`.scenarios/git-bisect/`.

**Answer the quiz first**, in `work/git-bisect/quiz.yaml`, then run
`uv run course check git-bisect`. The tasks are only checked once the quiz
passes. Wrong answers come with a link to the section to re-read.

Messed up the practice repo? From the course folder, run
`uv run course start git-bisect --reset-scenario` for a fresh one. Your work
there is gone after a reset (your files in `work/git-bisect/` are kept), so
redo what you need and make the bundle again.

### Task 1: Find the breaking commit by hand

1. Go into the practice repo, look around and see the failure:

   ```bash
   cd .scenarios/git-bisect
   git log --oneline
   uv run pytest -q test_report.py
   ```

   `main` has 29 commits (the same hashes for everyone). One test fails:
   `test_grade`. `git tag` lists two tags: `v0.1` (the first commit) and
   `v1.0` (the release, when every test passed).

2. Start the bisect: `main` is bad, `v1.0` is good.

   ```bash
   git bisect start
   git bisect bad
   git bisect good v1.0
   ```

   Git checks out the first commit to test:

   ```
   Bisecting: 4 revisions left to test after this (roughly 2 steps)
   [f035e574ab4e9263b884304ecccbad13b24501a5] Add report_card()
   ```

   The line in brackets is only the commit to test first. It is not the
   answer.

3. Test it, and answer:

   ```bash
   uv run pytest -q test_report.py
   ```

   A test fails: type `git bisect bad`. Every test passes: type
   `git bisect good`. Git checks out the next commit. Repeat until Git prints
   `<hash> is the first bad commit`. You test 4 commits in all (Git's
   "roughly 2 steps" is only an estimate).

4. Copy the first 7 characters of that hash into
   `work/git-bisect/bad_commit.txt` (it's in the editor's file list, under
   `work/git-bisect`). Only the hash: no other text. Save the file.

5. End the bisect, and go back to the course folder to check:

   ```bash
   git bisect reset
   cd ../..
   uv run course check git-bisect
   ```

   Task 1 should get a ✓.

### Task 2: Automate it with git bisect run

Now let Git do the stepping.

1. In the practice repo, check that the test command's exit code tells good
   from bad. First on `main`:

   ```bash
   cd .scenarios/git-bisect
   uv run pytest -q test_report.py
   echo $?
   ```

   It prints `1`: a test failed. Then on `v1.0`, and back:

   ```bash
   git switch --detach v1.0
   uv run pytest -q test_report.py
   echo $?
   git switch main
   ```

   It prints `0`: every test passed. (The two `git switch` lines are fine
   here because no bisect is running.)

2. Start a bisect between `main` (bad) and `v1.0` (good) in one line, and
   hand it the test command:

   ```bash
   git bisect start main v1.0
   git bisect run uv run pytest -q test_report.py
   ```

   Git runs the tests at every step on its own. Near the end it prints
   `<hash> is the first bad commit` (scroll up if more text follows it). It
   should be the same commit as in Task 1.

3. Create `work/git-bisect/bisect_run.txt`. On the first line, put the command
   you ran; under it, paste the line that ends `is the first bad commit`:

   ```
   git bisect run uv run pytest -q test_report.py
   <the whole hash> is the first bad commit
   ```

4. End the bisect and check:

   ```bash
   git bisect reset
   cd ../..
   uv run course check git-bisect
   ```

### Task 3: Fix the bug on a branch

1. In the practice repo, read what the first bad commit did (use the hash
   from `bad_commit.txt`):

   ```bash
   cd .scenarios/git-bisect
   git show <hash>
   ```

   (Type the real hash in place of `<hash>`, without the `< >`. If the output
   fills the screen, use the arrow keys to scroll and press `q` to leave.)

   The message says it tidies `grade()` up. Read each `-` and `+` line, and
   find the change that makes `grade(90)` return `'B'`. The "Grade bands"
   table in `README.md` (`cat README.md`) says what each grade should be.

2. Check that you're back on `main` (`git status` says `On branch main`; if
   it mentions bisecting, run `git bisect reset`). Then make the fix branch
   from `main`:

   ```bash
   git switch -c fix-grade main
   ```

3. Open `report.py` in the editor (`code report.py`), fix `grade()`, and
   save. Keep the tidier version: change as little as you need. Run the tests
   until every one passes:

   ```bash
   uv run pytest -q test_report.py
   ```

   `8 passed`. The tests were right all along, so fix `report.py`, not
   `test_report.py`.

4. Commit the fix with a message that names the bad commit:

   ```bash
   git commit -am "Fix grade() at the band edges, broken in <hash>"
   ```

5. Hand in the practice repo as a bundle, then check:

   ```bash
   git bundle create ../../work/git-bisect/answer.bundle --all
   cd ../..
   uv run course check git-bisect
   ```

6. Commit your `work/git-bisect/` folder (`bad_commit.txt`,
   `bisect_run.txt`, the bundle and the quiz), then push:

   ```bash
   git add -A
   git commit -m "git-bisect: find and fix the grade() bug"
   git push
   ```

That completes the module. Task 4 is optional.

### Task 4: Skip a commit you can't test

*Optional.* Pretend nobody had tagged v1.0, so the only commit you know is
good is the very first one, `v0.1`. That range has a commit where pytest
can't even load the code.

1. First, see the problem. In the practice repo:

   ```bash
   cd .scenarios/git-bisect
   git bisect start main v0.1
   git bisect run uv run pytest -q test_report.py
   ```

   The very first commit it checks is "Add top_students()", which has a syntax
   error: pytest exits with 2, bisect counts that as bad, and the answer is
   that commit. Wrong! End it with `git bisect reset`.

2. Create `work/git-bisect/check.py` with the script from
   [A check script that skips](#a-check-script-that-skips). Try it on `main`.
   If you did Task 3, you're on the `fix-grade` branch (which has the fix, so
   the script would print 0), so switch first. From the practice repo:

   ```bash
   git switch main
   uv run python ../../work/git-bisect/check.py
   echo $?
   ```

   `1`: a test fails on `main`.

3. Bisect again, with the script:

   ```bash
   git bisect start main v0.1
   git bisect run uv run python ../../work/git-bisect/check.py
   ```

   This time "Add top_students()" is skipped, and bisect finds the same first
   bad commit as in Task 1. (You can also do this one by hand: answer
   `git bisect skip` at "Add top_students()".)

4. Save the log **before** you reset, then end the bisect and check:

   ```bash
   git bisect log > ../../work/git-bisect/skip_log.txt
   git bisect reset
   cd ../..
   uv run course check git-bisect
   ```

   The log shows `# skip:` for "Add top_students()" and the first bad commit
   at the end. `git bisect reset` takes you back to the branch you started
   from. Commit and push `skip_log.txt` and `check.py`:

   ```bash
   git add -A
   git commit -m "git-bisect: skip the untestable commit"
   git push
   ```

## What you built

![High in the same tree most lanterns up the trunk are still misted, but among the few wiped clear a garden in bloom hangs directly below a withered one marked with a coral pennant, and at the top a short bough with its own blank signpost carries a new lantern in bloom beside a resting explorer, the way you found the first bad commit after testing only a few and fixed it on a branch from main.](images/what-you-built.webp)

That column is the report-card toolkit's `main`. Ten commits could have been
the one that broke `test_report.py`, and you looked into only four of them,
like the few lanterns wiped clear; then `git bisect run` did the looking for
you and stopped at the same place. The pair in the middle is that place: a
garden in bloom, and right above it the first one that has withered. The
coral pennant is the hash you saved in `bad_commit.txt` and named in your
fix's message. Bisect changed nothing: the old lanterns hang as they were.
Your fix is the new lantern on the `fix-grade` bough, growing from the top of
`main`, where every test passes again.

**Something to think about:** the test that caught this bug was already in
the repository on the day the bug was committed. It failed on every commit
after that, and nobody noticed, because nobody ran it. Bisect finds a bug
after the fact. What would have had to happen for the team to hear about it
the same day, and who, or what, should be running the tests? And which bugs
would still slip past that, so that you'd reach for bisect anyway?
