# Hints: Finding bugs with git bisect

## Task 1: Find the breaking commit by hand

<details><summary>Hint 1</summary>Make sure you're inside the practice repo: from the course folder, <code>cd .scenarios/git-bisect</code>. <code>pwd</code> should end in <code>.scenarios/git-bisect</code>.</details>
<details><summary>Hint 2</summary>Start with three commands: <code>git bisect start</code>, <code>git bisect bad</code> (you're on main, where a test fails), <code>git bisect good v1.0</code>. Then, at every step: <code>uv run pytest -q test_report.py</code>, and <code>git bisect bad</code> if it says <code>1 failed</code>, <code>git bisect good</code> if it says <code>8 passed</code> (or fewer tests, all passing: older commits have fewer tests).</details>
<details><summary>Hint 3</summary>Stop when Git prints a line ending in <code>is the first bad commit</code>. Copy the first 7 characters of that line into <code>work/git-bisect/bad_commit.txt</code>, save it, then run <code>git bisect reset</code>.</details>

### "is the commit just before the first bad one" or "is a commit bisect tested on the way, not its answer"

<details><summary>Hint 1</summary>Don't count commits yourself: copy the hash from the line <code>&lt;hash&gt; is the first bad commit</code>. That line is bisect's answer. The <code>[hash] message</code> lines before it, like the one bisect printed when you started, are only the commits it tested.</details>

### "good and bad got swapped"

<details><summary>Hint 1</summary>One wrong answer sends bisect down the wrong half. Look at the end of pytest's output at every step: <code>failed</code> anywhere means bad; only <code>passed</code> means good.</details>
<details><summary>Hint 2</summary><code>git bisect log</code> shows what you answered at each step. Start again with <code>git bisect reset</code>, then the three start commands.</details>

## Task 2: Automate it with git bisect run

<details><summary>Hint 1</summary>End any bisect first (<code>git bisect reset</code>). Then <code>git bisect start main v1.0</code> starts a new one with main as bad and v1.0 as good.</details>
<details><summary>Hint 2</summary><code>git bisect run uv run pytest -q test_report.py</code> runs the tests at every step. Scroll up to the line ending in <code>is the first bad commit</code>.</details>
<details><summary>Hint 3</summary>bisect_run.txt has two lines: the command, then the answer line, e.g.
<pre>
git bisect run uv run pytest -q test_report.py
1234abc... is the first bad commit
</pre>
(with the real hash, all 40 characters).</details>

### "doesn't have the command you ran" or "doesn't have bisect run's answer"

<details><summary>Hint 1</summary>bisect_run.txt needs two lines, and nothing else from older tries: the command, then the answer line. Delete any other lines.</details>
<details><summary>Hint 2</summary>Line 1 is the command exactly as you typed it, starting with <code>git bisect run</code>. Line 2 is the line from bisect's output that ends <code>is the first bad commit</code>, with the whole hash. It may be above a few lines of detail: scroll up.</details>

### "bisect run named ... not the first bad commit"

<details><summary>Hint 1</summary>bisect run believes the exit code. Try your command by hand on main and print its exit code: <code>uv run pytest -q test_report.py</code>, then <code>echo $?</code>. It should print 1. At v1.0 (<code>git switch --detach v1.0</code>) it should print 0. <code>git switch main</code> afterwards.</details>

## Task 3: Fix the bug on a branch

<details><summary>Hint 1</summary><code>git show &lt;hash&gt;</code> with the hash from bad_commit.txt. The old <code>grade()</code> checked <code>score &gt;= 90</code>. Look closely at the comparison in the new loop.</details>
<details><summary>Hint 2</summary>The new loop says <code>if score &gt; lowest:</code>. <code>&gt;</code> means "more than", so a score of exactly 90 isn't an A any more. It should be <code>&gt;=</code>, "at least".</details>
<details><summary>Hint 3</summary>The whole fix, from inside .scenarios/git-bisect, after <code>git bisect reset</code>:
<pre>
git switch -c fix-grade main
(change "score &gt; lowest" to "score &gt;= lowest" in report.py, save)
uv run pytest -q test_report.py
git commit -am "Fix grade() at the band edges, broken in &lt;hash&gt;"
git bundle create ../../work/git-bisect/answer.bundle --all
</pre></details>

### "no fix branch", "has no commits of its own yet" or "doesn't contain the practice repo"

<details><summary>Hint 1</summary>Run <code>pwd</code>. The bundle command must run inside the practice repo: the path ends in <code>.scenarios/git-bisect</code>. From the course folder, <code>cd .scenarios/git-bisect</code> first.</details>
<details><summary>Hint 2</summary>The fix must be a commit on its own branch: <code>git switch -c fix-grade main</code>, fix report.py, then <code>git commit -am "..."</code>. A fix you saved but didn't commit isn't in the bundle. Make the bundle again after committing.</details>

### "cut too short"

<details><summary>Hint 1</summary>A hash in a commit message needs at least 7 characters, so Git and the checker can tell which commit you mean. Fix the message of your newest commit with <code>git commit --amend -m "Fix grade() at the band edges, broken in &lt;hash&gt;"</code>, then make the bundle again.</details>

### "still wrong at the edge of a band"

<details><summary>Hint 1</summary>The tests pass, but they don't try every edge. Open README.md and read the "Grade bands" table. A score exactly on the lowest score of a band belongs to that band: 90 is an A, 80 a B, 70 a C, 60 a D.</details>
<details><summary>Hint 2</summary>Don't change the numbers in <code>BANDS</code>: they are right. The bug is the comparison. It should be <code>score &gt;= lowest</code>, not <code>score &gt; lowest</code>. Fix it, run <code>uv run pytest -q test_report.py</code>, commit, and make the bundle again.</details>

### "starts from ... an older commit"

<details><summary>Hint 1</summary>You made the branch while bisect still had an old commit checked out. <code>git bisect reset</code>, then <code>git switch fix-grade</code> and <code>git rebase main</code>: your fix commit is replayed on top of main.</details>

### "main in your bundle has new commits"

<details><summary>Hint 1</summary>You committed on main. Keep the fix on a branch: <code>git branch fix-grade main</code> (if you don't have it yet), then <code>git switch main</code> and <code>git reset --hard 3f69ba5</code>, main's newest commit before your change.</details>

### "was made while a bisect was still going"

<details><summary>Hint 1</summary>From inside .scenarios/git-bisect: <code>git bisect reset</code>, then make the bundle again. <code>git status</code> shouldn't mention bisecting.</details>

## Task 4: Skip a commit you can't test

<details><summary>Hint 1</summary>Start from the very first commit: <code>git bisect start main v0.1</code>. The first commit it checks out is "Add top_students()", where pytest can't load report.py.</details>
<details><summary>Hint 2</summary>By hand: at "Add top_students()" type <code>git bisect skip</code>, and answer good or bad at the other steps. Or put the check script from the lesson in <code>work/git-bisect/check.py</code> and run <code>git bisect run uv run python ../../work/git-bisect/check.py</code>.</details>
<details><summary>Hint 3</summary>Save the log before ending the bisect: <code>git bisect log &gt; ../../work/git-bisect/skip_log.txt</code>, then <code>git bisect reset</code>. If the log says "We are not bisecting", it was saved too late: bisect again.</details>

### "only skipped commits left to test"

<details><summary>Hint 1</summary>Your check script exited with 125 at too many commits. 125 is only for commits where pytest can't run the tests at all. If pytest exits with 1, the script must exit with 1 (bad); if it exits with 0, the script must exit with 0 (good). Compare it with the script in the lesson.</details>
