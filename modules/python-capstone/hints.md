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

## Task 2: Log a session, validated

<details><summary>Hint 1</summary>Three pieces, in three files: the <code>Session</code> model (<code>models.py</code>), saving it (<code>db.py</code>), and the <code>log</code> command that joins them (<code>__main__.py</code>). Write and try each piece at the <code>&gt;&gt;&gt;</code> prompt before the next (see <em>Trying it out</em>).</details>
<details><summary>Hint 2</summary>The model is <em>Recap: a Pydantic model</em> with other names. The subject is a plain <code>subject: str</code>, with one <code>field_validator("subject")</code> that strips the spaces, then raises <code>ValueError</code> unless the result is 1 to 40 characters long: <code>if not 1 &lt;= len(value) &lt;= 40:</code>. Don't give the subject <code>Field(min_length=..., max_length=...)</code>: <code>Field</code> rules run first and count the spaces, so <code>" " + "x" * 40</code> would be refused. The minutes are <code>Field(ge=1, le=600)</code>.</details>
<details><summary>Hint 3</summary>In <code>log</code>: take the options out, check there are two words left, build a dictionary <code>{"subject": ..., "minutes": ..., "day": ..., "note": ...}</code>, and call <code>Session.model_validate(fields)</code> inside <code>try:</code>. In <code>except ValidationError as err:</code>, loop over <code>err.errors()</code> and print <code>f"error: {where}: {problem['msg']}"</code>, then <code>return 1</code>. Only after that, open the database.</details>

### "default_factory"

<details><summary>Hint 1</summary><code>day: date = date.today()</code> works the date out once, when Python reads the class. Write <code>day: date = Field(default_factory=date.today)</code>: no brackets after <code>today</code>, so Pydantic calls it each time. See <em>A default worked out each time: default_factory</em>.</details>

### "STUDY_DB"

<details><summary>Hint 1</summary>Open the database at <code>os.environ.get("STUDY_DB", "study.db")</code>, and read it inside the function that runs the command, not once at the top of the file.</details>
<details><summary>Hint 2</summary>If the message says "STUDY_DB is read when the file loads", you wrote <code>DB = os.environ.get(...)</code> (or a default value like <code>def f(path=os.environ.get(...))</code>) outside any function. Python runs that once, when the file loads, before the command sets <code>STUDY_DB</code>. Move the <code>os.environ.get(...)</code> call inside the function. See <em>Recap: reading the command line</em>.</details>

### "the SQL text was broken" or "Never put values into SQL"

<details><summary>Hint 1</summary>Write a <code>?</code> where each value goes, and pass the values as a second argument: <code>conn.execute("INSERT INTO sessions (subject, minutes, day, note) VALUES (?, ?, ?, ?)", (...))</code>. Then <code>conn.commit()</code>. See <a href="../python-sql/lesson.md#parameters-never-build-sql-from-strings">Parameters: never build SQL from strings</a>.</details>

## Task 3: Reports

<details><summary>Hint 1</summary>Build up from the bottom: <code>totals</code> and <code>study_days</code> in <code>db.py</code>, then <code>week_start</code>, <code>streak</code> and <code>report_lines</code> in <code>reports.py</code>, then the commands in <code>main</code>. The checks test each function on its own first, so their messages point at the piece that's wrong.</details>
<details><summary>Hint 2</summary><code>totals</code> is one <code>SELECT subject, SUM(minutes) AS total FROM sessions ... GROUP BY subject ORDER BY total DESC, subject</code>, with <code>WHERE day &gt;= ?</code> before <code>GROUP BY</code> only when <code>since</code> isn't <code>None</code>. Pass <code>since.isoformat()</code> as the value.</details>
<details><summary>Hint 3</summary><code>streak</code>: if <code>today</code> is in the set, start there; else if yesterday is, start there; else return 0. Then count while the day is in the set, stepping back with <code>day = day - timedelta(days=1)</code>.</details>

### "8 days" or "7 days before" or "week_start"

<details><summary>Hint 1</summary>"The last 7 days, today included" starts <strong>6</strong> days before today: <code>today - timedelta(days=6)</code>. And the first day counts: <code>day &gt;= ?</code>, not <code>day &gt; ?</code>.</details>

### "the streak ends yesterday"

<details><summary>Hint 1</summary>When there's nothing today yet, the day isn't over: start counting from yesterday instead. Only if there's nothing yesterday either is the streak 0.</details>

### "if today is None"

<details><summary>Hint 1</summary>Use <code>date.today()</code> in one place only: at the top of <code>main</code>, <code>if today is None: today = date.today()</code>. Everything else (the default day of <code>log</code>, the week, the streak) uses the <code>today</code> that <code>main</code> passes on.</details>

### The report's lines don't match

<details><summary>Hint 1</summary>Work out three numbers first: the total, the name width (<code>max</code> of the names' lengths, with <code>"Total"</code> among the names) and the minutes width (<code>len(str(total))</code>). Then each line is <code>f"{subject:&lt;{width}}  {minutes:&gt;{digits}} min"</code>. See <a href="../python-text/lesson.md#lining-things-up-with-f-strings">Lining things up with f-strings</a>.</details>

## Task 4: Test it

<details><summary>Hint 1</summary>Make <code>work/python-capstone/tests/test_studytrack.py</code>, add the <code>[tool.pytest.ini_options]</code> lines from Task 4 to <code>pyproject.toml</code>, and run <code>uv run pytest work/python-capstone/tests</code> until they pass.</details>
<details><summary>Hint 2</summary>Write one small test per rule in the brief. For the database, make a fresh one with the <code>tmp_path</code> fixture: <code>conn = connect(tmp_path / "test.db")</code>, save a few <code>Session</code>s with <code>add_session</code>, and compare <code>totals(conn)</code> with the list you expect.</details>
<details><summary>Hint 3</summary>The message after "Your tests still pass on" says which bug slipped past, and how to write a test that catches it. Add that test, run your tests, check again.</details>

### "pass on your code but fail on the checks' own"

<details><summary>Hint 1</summary>Your tests may only use what <em>How it fits together</em> promises. A test of your own helper function, or of an error message's exact words, fails on the checks' copy of studytrack, which doesn't have them. Test the promised functions instead (see <em>Test only what the brief promises</em>).</details>

## Task 5: Ship it with CI and a tag

<details><summary>Hint 1</summary>Do it in the lesson's order: <code>uv add --dev pytest</code>, the two workflow files, then the version, changelog and lock, then one commit with all of it, then the tag. Check after each step: the checks say what's next.</details>
<details><summary>Hint 2</summary>Copy both workflows from the lesson exactly, into <code>.github/workflows/</code> at the top of the course (next to <code>check.yml</code> and your <code>reportcard-*.yml</code> files). Their names start with <code>studytrack-</code>.</details>
<details><summary>Hint 3</summary>The release commit has everything in it: <code>git add .github/workflows/studytrack-tests.yml .github/workflows/studytrack-release.yml work/python-capstone</code>, then <code>git commit -m "studytrack: release 1.0.0"</code> and <code>git push</code>. Then <code>git tag -a studytrack-v1.0.0 -m "studytrack 1.0.0"</code> and <code>git push origin studytrack-v1.0.0</code>.</details>

### "haven't committed it yet"

<details><summary>Hint 1</summary>A release is a commit. Commit <code>pyproject.toml</code>, <code>CHANGELOG.md</code>, <code>uv.lock</code> and both workflows together, then push. See <em>The release commit and its tag</em>.</details>

### "uv.lock ... out of date"

<details><summary>Hint 1</summary>Run <code>(cd work/python-capstone && uv lock)</code> after every change to the version or the dependencies, and commit <code>uv.lock</code> with the release.</details>

### "the tagged commit" or "it's on the commit with version 1.0.0"

<details><summary>Hint 1</summary>GitHub runs the workflows as they are in the tagged commit. If you tagged before committing everything, move the tag: the message shows the commands. As in <a href="../git-releases/lesson.md#fixing-a-tag">Fixing a tag</a>, delete it here and on GitHub, make it again on the right commit, and push it.</details>

### "is reportcard's" or "Each package has its own changelog"

<details><summary>Hint 1</summary>Two packages live in this repository. studytrack's things all have studytrack in their names, or sit in <code>work/python-capstone</code>. Leave reportcard's files as they are. See <em>Two packages in one repository</em>.</details>

## Task 6: Containerise it

<details><summary>Hint 1</summary>This task is optional. Docker must work first: <code>docker info</code> in the terminal shows a server version.</details>
<details><summary>Hint 2</summary>Copy the <code>Dockerfile</code> and <code>.dockerignore</code> from Task 6 into <code>work/python-capstone</code>. Build with <code>docker build -t studytrack work/python-capstone</code> and read any error from its <code>ERROR</code> line.</details>
<details><summary>Hint 3</summary>If the report is empty in the second container, the sessions were saved inside the first one. <code>ENV STUDY_DB=/data/study.db</code> puts them in the mounted folder. See <a href="../docker/lesson.md#folders--v">Folders: -v</a>.</details>
