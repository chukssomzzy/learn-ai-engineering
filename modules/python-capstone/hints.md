# Hints: Capstone: study tracker

Each hint is a little more explicit than the one before. Open one, try again, and only then
open the next. If a check's message quotes a phrase, look for that phrase in the headings below.

## Task 1: Set up the package

<details><summary>Hint 1</summary>Four files: <code>work/python-capstone/pyproject.toml</code> (copy it from Task 1), and in the folder <code>work/python-capstone/studytrack</code>, <code>__init__.py</code> and <code>__main__.py</code>. Check after each one.</details>
<details><summary>Hint 2</summary><code>main</code> is the same shape as in <em>Modules, packages and uv</em> (<a href="../python-packages/lesson.md#commands-entry-points">Commands: entry points</a>): <code>def main(argv=None):</code>, then <code>if argv is None: argv = sys.argv[1:]</code>, then <code>if not argv:</code> print the usage line and <code>return 1</code>.</details>
<details><summary>Hint 3</summary>The last two lines of <code>__main__.py</code> are <code>if __name__ == "__main__":</code> and, indented, <code>sys.exit(main())</code>. Without them, <code>python -m studytrack</code> reads the file and does nothing.</details>

### "called sys.exit" or "not a whole number"

<details><summary>Hint 1</summary><code>main</code> gives back its exit code with <code>return 1</code> or <code>return 0</code>. Only the line at the bottom of the file calls <code>sys.exit(main())</code>. Every way out of <code>main</code> needs a <code>return</code>: a function that reaches its end without one gives back <code>None</code>.</details>

### "runs ... in ..., but the brief's main is in studytrack/__main__.py"

<details><summary>Hint 1</summary>In <code>[project.scripts]</code>, write exactly <code>study = "studytrack.__main__:main"</code>: the module <code>studytrack.__main__</code> (with dots, no <code>.py</code>), a colon, then the function <code>main</code>.</details>

## Task 2: The Session model

<details><summary>Hint 1</summary>The model is <em>Recap: a Pydantic model</em> with other names, in <code>models.py</code>. The fields are <code>subject: str</code>, <code>minutes: int</code>, <code>day: date</code> and <code>note: str | None = None</code>. Try it at the <code>&gt;&gt;&gt;</code> prompt before you check (see <em>Trying it out</em>).</details>
<details><summary>Hint 2</summary>The subject is a plain <code>subject: str</code>, with one <code>field_validator("subject")</code> that strips the spaces, then raises <code>ValueError</code> unless the result is 1 to 40 characters long: <code>if not 1 &lt;= len(value) &lt;= 40:</code>. Don't give the subject <code>Field(min_length=..., max_length=...)</code>: <code>Field</code> rules run first and count the spaces, so <code>" " + "x" * 40</code> would be refused.</details>
<details><summary>Hint 3</summary>The minutes are <code>Field(ge=1, le=600)</code>. The day is <code>day: date = Field(default_factory=date.today)</code>.</details>

### "default_factory"

<details><summary>Hint 1</summary><code>day: date = date.today()</code> works the date out once, when Python reads the class. Write <code>day: date = Field(default_factory=date.today)</code>: no brackets after <code>today</code>, so Pydantic calls it each time. See <em>A default worked out each time: default_factory</em>.</details>

## Task 3: Save and log

<details><summary>Hint 1</summary>Two pieces, in two files: saving a <code>Session</code> (<code>db.py</code>) and the <code>log</code> command that joins them (<code>__main__.py</code>). Write and try each piece at the <code>&gt;&gt;&gt;</code> prompt before the next (see <em>Trying it out</em>).</details>
<details><summary>Hint 2</summary>In <code>log</code>: take the options out, check there are two words left, build a dictionary <code>{"subject": ..., "minutes": ..., "day": ..., "note": ...}</code>, and call <code>Session.model_validate(fields)</code> inside <code>try:</code>. In <code>except ValidationError as err:</code>, loop over <code>err.errors()</code> and print <code>f"error: {where}: {problem['msg']}"</code>, then <code>return 1</code>. Only after that, open the database.</details>

### "STUDY_DB"

<details><summary>Hint 1</summary>Open the database at <code>os.environ.get("STUDY_DB", "study.db")</code>, and read it inside the function that runs the command, not once at the top of the file.</details>
<details><summary>Hint 2</summary>If the message says "STUDY_DB is read when the file loads", you wrote <code>DB = os.environ.get(...)</code> (or a default value like <code>def f(path=os.environ.get(...))</code>) outside any function. Python runs that once, when the file loads, before the command sets <code>STUDY_DB</code>. Move the <code>os.environ.get(...)</code> call inside the function. See <em>Recap: reading the command line</em>.</details>

### "the SQL text was broken" or "Never put values into SQL"

<details><summary>Hint 1</summary>Write a <code>?</code> where each value goes, and pass the values as a second argument: <code>conn.execute("INSERT INTO sessions (subject, minutes, day, note) VALUES (?, ?, ?, ?)", (...))</code>. Then <code>conn.commit()</code>. See <a href="../python-sql/lesson.md#parameters-never-build-sql-from-strings">Parameters: never build SQL from strings</a>.</details>

### "crashed with IndexError" or "An option the command doesn't know"

<details><summary>Hint 1</summary>In the loop that takes the options out, a word that starts with <code>--</code> is an option. Only <code>--day</code> and <code>--note</code> are real ones, and each needs a word after it. Before you read <code>args[i + 1]</code>, check <code>i + 1 &lt; len(args)</code>. For a missing value, or for any other word that starts with <code>--</code> (like <code>--days</code>), print an <code>error:</code> line and return 1, before the database is opened. See <em>Recap: reading the command line</em>.</details>

### "is in the future" or "is not in the future"

<details><summary>Hint 1</summary>After <code>Session.model_validate(...)</code> works, compare the day with <code>today</code>: <code>if session.day &gt; today:</code>, print <code>f"error: day: {session.day.isoformat()} is in the future"</code> with <code>file=sys.stderr</code>, and <code>return 1</code>, before you open the database. Use the <code>today</code> that <code>main</code> was given, never <code>date.today()</code>: a test chooses it. And use <code>&gt;</code>, not <code>&gt;=</code>: today itself is fine.</details>

### "if today is None"

<details><summary>Hint 1</summary>Use <code>date.today()</code> in one place only: at the top of <code>main</code>, <code>if today is None: today = date.today()</code>. Don't write it as a default (<code>today=date.today()</code>) or in a constant (<code>TODAY = date.today()</code>): Python works those out once, when the file loads. Everything else (the default day of <code>log</code>, and later the week and the streak) uses the <code>today</code> that <code>main</code> passes on.</details>

## Task 4: Totals, the week and the streak

<details><summary>Hint 1</summary>Build up from the bottom: <code>totals</code> and <code>study_days</code> in <code>db.py</code>, then <code>week_start</code>, <code>streak</code> and <code>report_lines</code> in <code>reports.py</code>. The checks test each function on its own, so their messages point at the piece that's wrong.</details>
<details><summary>Hint 2</summary><code>totals</code> is one <code>SELECT subject, SUM(minutes) AS total FROM sessions ... GROUP BY subject ORDER BY total DESC, subject</code>, with <code>WHERE day &gt;= ?</code> before <code>GROUP BY</code> only when <code>since</code> isn't <code>None</code>. Pass <code>since.isoformat()</code> as the value.</details>
<details><summary>Hint 3</summary><code>streak</code>: if <code>today</code> is in the set, start there; else if yesterday is, start there; else return 0. Then count while the day is in the set, stepping back with <code>day = day - timedelta(days=1)</code>.</details>

### "8 days" or "7 days before" or "week_start"

<details><summary>Hint 1</summary>"The last 7 days, today included" starts <strong>6</strong> days before today: <code>today - timedelta(days=6)</code>. And the first day counts: <code>day &gt;= ?</code>, not <code>day &gt; ?</code>.</details>

### "nothing today yet"

<details><summary>Hint 1</summary>When there's nothing today yet, the day isn't over: start counting from yesterday instead. Only if there's nothing yesterday either is the streak 0.</details>

### The report's lines don't match

<details><summary>Hint 1</summary>Work out three numbers first: the total, the name width (<code>max</code> of the names' lengths, with <code>"Total"</code> among the names) and the minutes width (<code>len(str(total))</code>). Then each line is <code>f"{subject:&lt;{width}}  {minutes:&gt;{digits}} min"</code>. See <a href="../python-text/lesson.md#lining-things-up-with-f-strings">Lining things up with f-strings</a>.</details>

## Task 5: The report and streak commands

<details><summary>Hint 1</summary>Each command is a few lines: open the database the same way <code>log</code> does, call the function from Task 4, print what it gives back, and <code>return 0</code>. Add them to <code>main</code> next to <code>log</code>.</details>
<details><summary>Hint 2</summary><code>report</code> takes only <code>--week</code> (or nothing). <code>--week</code> means <code>since=week_start(today)</code>. Anything else prints the usage line and returns 1. Print <code>report_lines(rows)</code>, one per line, or <code>No sessions yet.</code> when <code>rows</code> is empty.</details>
<details><summary>Hint 3</summary><code>streak</code> prints <code>Streak: 1 day</code> for 1 and <code>Streak: N days</code> for anything else, <code>Streak: 0 days</code> too.</details>

### "Extra words after report" or "streak takes no more words"

<details><summary>Hint 1</summary>Only <code>report</code> and <code>report --week</code> are commands, and <code>streak</code> alone. Check the whole list of words after the command: <code>if args == ["--week"]</code> / <code>elif args == []</code> for report, and <code>if args:</code> for streak. Anything else prints the usage line (<code>file=sys.stderr</code>) and returns 1.</details>

### "study streak with today"

<details><summary>Hint 1</summary>Give <code>streak</code> the <code>today</code> that <code>main</code> was given, not <code>date.today()</code>: <code>streak(study_days(conn), today)</code>. When there's nothing today yet, <code>streak</code> counts from yesterday.</details>

### "nothing was saved in the last 7 days"

<details><summary>Hint 1</summary>Decide whether to print <code>No sessions yet.</code> from the rows you are about to print: <code>--week</code>'s rows, not the whole table's.</details>

## Task 6: Test it

<details><summary>Hint 1</summary>Make <code>work/python-capstone/tests/test_studytrack.py</code> and <code>work/python-capstone/tests/conftest.py</code> (it holds the <code>db</code> fixture from <em>Testing the command</em>), add the <code>[tool.pytest.ini_options]</code> lines from Task 6 to <code>pyproject.toml</code>, and run <code>uv run pytest work/python-capstone/tests</code> until they pass.</details>
<details><summary>Hint 2</summary>Write one small test per rule in the brief. For the database, ask for the <code>db</code> fixture: it is a fresh, empty database. Save a few <code>Session</code>s with <code>add_session(db, ...)</code>, and compare <code>totals(db)</code> with the list you expect.</details>
<details><summary>Hint 3</summary>The message after "Your tests still pass on" says which bug slipped past, and how to write a test that catches it. Add that test, run your tests, check again.</details>

### "pass on your code but fail on the checks' own"

<details><summary>Hint 1</summary>Your tests may only use what <em>How it fits together</em> promises. A test of your own helper function, or of an error message's exact words, fails on the checks' copy of studytrack, which doesn't have them. Test the promised functions instead (see <em>Test only what the brief promises</em>).</details>
<details><summary>Hint 2</summary>Does the failing test read <code>capsys.readouterr().out</code> or <code>.err</code>? The error lines and the usage line go to stderr (<code>print(..., file=sys.stderr)</code>), so a test of them reads <code>.err</code>. The <code>Logged</code> line, the report and the streak are plain <code>print()</code>s, so a test of them reads <code>.out</code>. Use the same stream for every error and usage line.</details>

### "study log saves the wrong number of minutes", "ignores --day" or "returns 0 when the input is bad"

<details><summary>Hint 1</summary>These bugs are in the <code>log</code> command, not in a piece like <code>totals</code>, so only a test that calls <code>main</code> can catch them. Read <em>Testing the command: main, monkeypatch and capsys</em>: it has both tests, ready to copy.</details>
<details><summary>Hint 2</summary>Put the <code>db</code> fixture from the lesson in <code>tests/conftest.py</code>, and ask for it in the test: <code>def test_log_saves_the_session(db, capsys):</code>. It sets <code>STUDY_DB</code> to a file of its own, so <code>main</code> saves there. Call <code>main([...], today=date(2026, 3, 10))</code> and keep what it returns. Then read back what was saved with <code>totals(db)</code> or <code>study_days(db)</code>. For a bad input, check the returned code is <code>1</code>.</details>
<details><summary>Hint 3: "pytest can't find one" (a fixture)?</summary>The fixture must be in a file called exactly <code>conftest.py</code>, inside the <code>tests</code> folder, next to <code>test_studytrack.py</code>, and marked with <code>@pytest.fixture</code> directly above its <code>def</code>.</details>

### "uses skipif", "skips tests" or "marks a test xfail"

<details><summary>Hint 1</summary>Delete the <code>@pytest.mark.skipif</code>, <code>@pytest.mark.skip</code>, <code>@pytest.mark.xfail</code> or <code>pytest.skip(...)</code> line. A test that is skipped never catches a bug. If the test fails, find out why (see <em>Test only what the brief promises</em>), or delete the test.</details>

## Task 7: CI on every push

<details><summary>Hint 1</summary>Do it in the lesson's order: <code>uv add --dev pytest</code>, the tests workflow, then one commit with both, then push. Check after each step: the checks say what's next.</details>
<details><summary>Hint 2</summary>Copy the workflow from the lesson exactly, into <code>.github/workflows/</code> at the top of the course (next to <code>check.yml</code> and your <code>reportcard-*.yml</code> files). Its name starts with <code>studytrack-</code>.</details>
<details><summary>Hint 3</summary>The commit holds the workflow and the package, with its lock: <code>git add .github/workflows/studytrack-tests.yml work/python-capstone</code>, then <code>git commit -m "studytrack: CI on every push"</code> and <code>git push</code>.</details>

### "Failed to spawn" or "doesn't list pytest"

<details><summary>Hint 1</summary>On GitHub, <code>uv run pytest</code> runs in the package's own environment, which only has what <code>pyproject.toml</code> asks for. Add pytest as a dev dependency, from the course folder: <code>(cd work/python-capstone &amp;&amp; uv add --dev pytest)</code>. Then commit <code>pyproject.toml</code> and <code>uv.lock</code>. If the message says pytest is in <code>[project] dependencies</code>, move it: <code>uv remove pytest</code> first, then <code>uv add --dev pytest</code>.</details>

### "is directly under on:", "One * stops" or "paths: doesn't match"

<details><summary>Hint 1</summary>These are about indentation and the file patterns in the workflow. <code>paths:</code> goes under <code>push:</code> (and under <code>pull_request:</code>), each indented 2 more spaces than the line above it, and so do <code>tags:</code> in the release workflow. Copy the YAML from the lesson exactly, and use <code>"work/python-capstone/**"</code> with two stars: one <code>*</code> stops at a <code>/</code>, so it would miss the files inside the package folder.</details>

### "reportcard's folder"

<details><summary>Hint 1</summary>Two packages live in this repository. This workflow tests studytrack, so its <code>paths:</code> and its <code>working-directory</code> name <code>work/python-capstone</code>, not <code>work/python-packages</code> (reportcard's). Leave reportcard's files as they are. See <em>Two packages in one repository</em>.</details>

## Task 8: Release 1.0.0

<details><summary>Hint 1</summary>Do it in the lesson's order: the release workflow, then the version, the changelog and the lock, then one release commit, then the tag. Check after each step: the checks say what's next.</details>
<details><summary>Hint 2</summary>Copy the release workflow from the lesson exactly, into <code>.github/workflows/</code> at the top of the course. Its name starts with <code>studytrack-</code>.</details>
<details><summary>Hint 3</summary>The release commit holds the release workflow, the version, the changelog and the lock: <code>git add .github/workflows/studytrack-release.yml work/python-capstone</code>, then <code>git commit -m "studytrack: release 1.0.0"</code> and <code>git push</code>. Then <code>git tag -a studytrack-v1.0.0 -m "studytrack 1.0.0"</code> and <code>git push origin studytrack-v1.0.0</code>.</details>

### "haven't committed it yet", "isn't committed yet" or "is saved, but not committed yet"

<details><summary>Hint 1</summary>A release is a commit. Commit <code>pyproject.toml</code>, <code>CHANGELOG.md</code>, <code>uv.lock</code> and the release workflow together, then push. See <em>The release commit and its tag</em>.</details>

### "is only on your computer" or "is a lightweight tag"

<details><summary>Hint 1</summary><code>git push</code> doesn't send tags. Push the tag by name: <code>git push origin studytrack-v1.0.0</code>.</details>
<details><summary>Hint 2</summary>A release is tagged with an <em>annotated</em> tag, made with <code>git tag -a studytrack-v1.0.0 -m "studytrack 1.0.0"</code>. A plain <code>git tag studytrack-v1.0.0</code> makes a lightweight one. The message shows the commands that replace it (the commit doesn't change). See <em>The release commit and its tag</em>.</details>

### "doesn't give its token permission" or "runs gh without a token"

<details><summary>Hint 1</summary>The release workflow makes a GitHub release with <code>gh</code>, so it needs two things from the lesson's YAML: <code>permissions:</code> with <code>contents: write</code> at the left edge (not inside a job), and, on the step that runs <code>gh release create</code>, <code>env:</code> with <code>GH_TOKEN: ${{ github.token }}</code>. Copy <em>The release workflow</em> exactly.</details>

### The changelog's "has no section for", "has no date" or "year-month-day"

<details><summary>Hint 1</summary>The 1.0.0 section's heading is exactly <code>## [1.0.0] - 2026-03-10</code> with your own date (<code>date +%F</code> prints today's): two <code>#</code>, the version in square brackets, a dash, and the date as year-month-day. Under it, a <code>### Added</code> line, then your bullets, each starting with <code>- </code>. See <em>The release commit and its tag</em>.</details>

### "uv.lock ... out of date"

<details><summary>Hint 1</summary>Run <code>(cd work/python-capstone && uv lock)</code> after every change to the version or the dependencies, and commit <code>uv.lock</code> with the release.</details>

### "the tagged commit" or "it's on the commit with version 1.0.0"

<details><summary>Hint 1</summary>GitHub runs the workflows as they are in the tagged commit. If you tagged before committing everything (the version, the changelog, the lock and the release workflow), move the tag: the message shows the commands. As in <a href="../git-releases/lesson.md#fixing-a-tag">Fixing a tag</a>, delete it here and on GitHub, make it again on the right commit, and push it.</details>

### "is reportcard's" or "Each package has its own changelog"

<details><summary>Hint 1</summary>Two packages live in this repository. studytrack's things all have studytrack in their names, or sit in <code>work/python-capstone</code>. Leave reportcard's files as they are. See <em>Two packages in one repository</em>.</details>

## Task 9: Containerise it

<details><summary>Hint 1</summary>This task is optional. Docker must work first: <code>docker info</code> in the terminal shows a server version.</details>
<details><summary>Hint 2</summary>Copy the <code>Dockerfile</code> and <code>.dockerignore</code> from Task 9 into <code>work/python-capstone</code>. Build with <code>docker build -t studytrack work/python-capstone</code> and read any error from its <code>ERROR</code> line.</details>
<details><summary>Hint 3</summary>If the report is empty in the second container, the sessions were saved inside the first one. <code>ENV STUDY_DB=/data/study.db</code> puts them in the mounted folder. See <a href="../docker/lesson.md#folders--v">Folders: -v</a>.</details>
