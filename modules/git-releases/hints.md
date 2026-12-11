# Hints: Tags, releases and CI

## Task 1: Run the tests on every push

<details><summary>Hint 1</summary>Three things make this task: tests in <code>work/python-packages/tests</code> that pass, pytest in the package's <code>pyproject.toml</code> (<code>(cd work/python-packages && uv add --dev pytest)</code>), and the file <code>.github/workflows/reportcard-tests.yml</code>. Do them in that order, and check after each.</details>
<details><summary>Hint 2</summary>The workflow file goes in the <code>.github/workflows</code> folder at the very top of the course, next to <code>check.yml</code>. Don't change <code>check.yml</code>: make a new file beside it. From the terminal, in the course folder: <code>mkdir -p .github/workflows</code>, then <code>code .github/workflows/reportcard-tests.yml</code>.</details>
<details><summary>Hint 3</summary>Copy the workflow from the lesson's <em>A workflow file</em> section exactly. Every space counts: <code>on:</code> and <code>jobs:</code> start at the left edge, and each level goes 2 spaces further in.</details>

### "This module ships the reportcard package you built"

<details><summary>Hint 1</summary>This module needs the package from <em>Modules, packages and uv</em>. Run <code>uv run course check python-packages</code> and finish its Tasks 1 to 5 first.</details>

### "Your package has no tests yet"

<details><summary>Hint 1</summary>Make the folder <code>work/python-packages/tests</code>, and in it <code>test_reportcard.py</code> with the tests from the lesson's <em>No tests yet?</em> section. Add the <code>[tool.pytest.ini_options]</code> lines to the end of <code>pyproject.toml</code> too.</details>

### "doesn't list pytest"

<details><summary>Hint 1</summary>Run, from the course folder: <code>(cd work/python-packages && uv add --dev pytest)</code>. Then open <code>work/python-packages/pyproject.toml</code>: it now ends with a <code>[dependency-groups]</code> table with pytest in <code>dev</code>. Commit <code>pyproject.toml</code> and <code>uv.lock</code>.</details>

### "GitHub only looks in one folder" or "names end in .yml or .yaml"

<details><summary>Hint 1</summary>The file must be exactly <code>.github/workflows/reportcard-tests.yml</code>, starting from the top of the course (not inside <code>work/</code>). The folder is <code>.github</code> with a dot, then <code>workflows</code> with an s.</details>
<details><summary>Hint 2</summary>The message shows an <code>mv</code> command that moves it to the right place. Run it from the course folder.</details>

### "isn't valid YAML" or "starts with a tab"

<details><summary>Hint 1</summary>The message shows the line where the YAML reader gave up. The mistake is on that line or the one just above. Compare both with the lesson's workflow, space by space.</details>
<details><summary>Hint 2</summary>Lines at the same level start in the same column. In <code>steps:</code>, a step's <code>run:</code> lines up with its <code>name:</code>, two spaces in from the <code>-</code>. Use spaces only: if your editor puts in a tab, delete it and type spaces.</details>

### "is directly under `on:`" or "runs on every push"

<details><summary>Hint 1</summary><code>paths:</code> is a filter of <code>push:</code>, so it's indented 2 more spaces than <code>push:</code>, and its patterns 2 more again:
<pre>
on:
  push:
    paths:
      - "work/python-packages/**"
      - ".github/workflows/reportcard-tests.yml"
</pre></details>

### "One * stops at a /" or "matches nothing"

<details><summary>Hint 1</summary>A pattern must match file names, like <code>work/python-packages/reportcard/grades.py</code>. Use two stars, which go into subfolders: <code>"work/python-packages/**"</code>.</details>

### "runs in the top of the repository" or "runs pytest without uv"

<details><summary>Hint 1</summary>Commands start at the top of the repository. Make them start in the package's folder, with this inside the job, at the same level as <code>runs-on:</code>:
<pre>
    defaults:
      run:
        working-directory: work/python-packages
</pre>
and run the tests with <code>run: uv run pytest</code>.</details>

### "Some of the package's tests fail"

<details><summary>Hint 1</summary>On GitHub, a failing test turns the run red, so the check wants them green first. Run them yourself, from the course folder: <code>(cd work/python-packages && uv run pytest)</code>. The message shows the first failing test. Fix the test or the code, then check again.</details>

### "has no checkout step" or "doesn't set up uv"

<details><summary>Hint 1</summary>A runner starts empty. The first two steps of the job are always:
<pre>
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
</pre>
then your <code>run:</code> step.</details>

### "steps run from top to bottom"

<details><summary>Hint 1</summary>Steps run in the order you write them, so the job needs the checkout step first, then the setup-uv step, then the step that runs your tests. Move the one the message names above the others.</details>

### "doesn't know the key", "has no `runs-on:`", "isn't a list" or "with no version"

<details><summary>Hint 1</summary>These are shape mistakes. Compare your file with the lesson's workflow, line by line. A job holds <code>runs-on:</code> and <code>steps:</code>, and each step starts with <code>- </code>. A <code>uses:</code> step needs an <code>@</code> and a version, like <code>actions/checkout@v7</code>.</details>

### "only when you push a tag"

<details><summary>Hint 1</summary>The tests workflow runs on commits, so it has no <code>tags:</code> filter. A <code>tags:</code> filter belongs to the release workflow in the optional Task 4. Remove it from <code>reportcard-tests.yml</code>.</details>

## Task 2: Prepare the release

<details><summary>Hint 1</summary>Three files change in one commit: <code>version = "0.2.0"</code> in <code>work/python-packages/pyproject.toml</code>, a new <code>work/python-packages/CHANGELOG.md</code>, and <code>work/python-packages/uv.lock</code> (run <code>(cd work/python-packages && uv lock)</code> after the version change). Run <code>date +%F</code> for today's date.</details>
<details><summary>Hint 2</summary>The changelog's version heading is <code>## [0.2.0] - </code> and today's date as year-month-day, like <code>2026-12-08</code>. Under it, <code>### Added</code>, then lines starting with <code>- </code>.</details>
<details><summary>Hint 3</summary>Then:
<pre>
(cd work/python-packages && uv lock)
git add work/python-packages/pyproject.toml work/python-packages/CHANGELOG.md work/python-packages/uv.lock
git commit -m "reportcard: release 0.2.0"
git push
</pre></details>

### "haven't committed it yet" or "saved, but not committed"

<details><summary>Hint 1</summary>The checks read what's committed. Run the <code>git add</code>, <code>git commit</code> and <code>git push</code> lines in the message.</details>

### "has no section for" or "starts with exactly two #"

<details><summary>Hint 1</summary>The heading must hold the same version as <code>pyproject.toml</code>, exactly, between square brackets: <code>## [0.2.0] - 2026-12-08</code>. Two <code>#</code>, a space, the bracket.</details>

### "has no date" or "year-month-day"

<details><summary>Hint 1</summary>After the version: a space, a dash, a space, and the date with dashes, year first: <code>## [0.2.0] - 2026-12-08</code>.</details>

### "uses only these six" or "need a kind of change above them"

<details><summary>Hint 1</summary>Put <code>### Added</code> on its own line between the version heading and your <code>- </code> lines. The other kinds are Changed, Deprecated, Removed, Fixed and Security.</details>

### "the course's own changelog"

<details><summary>Hint 1</summary>The <code>CHANGELOG.md</code> at the top of the course belongs to the course. Undo your edit there (<code>git restore CHANGELOG.md</code>) and make a new one in <code>work/python-packages/</code>.</details>

## Task 3: Tag the release

<details><summary>Hint 1</summary>Make sure the release commit is pushed and you're on it: <code>git switch main</code>, then <code>git log --oneline -1</code> shows <code>reportcard: release 0.2.0</code>.</details>
<details><summary>Hint 2</summary>Make an annotated tag, with a message: <code>git tag -a reportcard-v0.2.0 -m "reportcard 0.2.0"</code>.</details>
<details><summary>Hint 3</summary><code>git push</code> doesn't send tags. Push it by name: <code>git push origin reportcard-v0.2.0</code>. <code>git ls-remote --tags origin</code> shows it on GitHub.</details>

### "without the package's name" or "the checks look for exactly"

<details><summary>Hint 1</summary>The name is <code>reportcard-v</code> and the version: <code>reportcard-v0.2.0</code>. The message lists the commands that make the right tag on the same commit and remove the wrong one. Run them in order.</details>

### "is a lightweight tag"

<details><summary>Hint 1</summary>You left out <code>-a</code>. Delete the tag (<code>git tag -d reportcard-v0.2.0</code>) and make it again with <code>-a</code> and <code>-m</code>. The message has every command, including the one that removes the old tag from GitHub if you had pushed it.</details>

### "A release tag goes on the commit that set the version"

<details><summary>Hint 1</summary>You tagged a commit from before the version change. <code>git log --oneline</code> shows which commit has <code>reportcard: release 0.2.0</code>. Move the tag there with the commands in the message: a tag is only a label, so the commits don't change.</details>

### "is only in your Codespace" or "There's no reportcard-v... tag yet" (on GitHub)

<details><summary>Hint 1</summary>Push the tag: <code>git push origin reportcard-v0.2.0</code>. The checks on GitHub only see tags you pushed.</details>

### "GitHub has an older" or "you pushed the tag, but not main"

<details><summary>Hint 1</summary>If you remade the tag after pushing it, GitHub still has the old one: <code>git push origin --delete reportcard-v0.2.0</code>, then <code>git push origin reportcard-v0.2.0</code>. If the message says main isn't pushed: <code>git switch main</code>, then <code>git push</code>.</details>

## Task 4: Publish releases from tags

<details><summary>Hint 1</summary>Copy the whole release workflow from the lesson's <em>Permissions and the token</em> section into <code>.github/workflows/reportcard-release.yml</code>.</details>
<details><summary>Hint 2</summary>GitHub runs the workflow as it is in the tagged commit. So after adding it, make a new release: version 0.3.0 in <code>pyproject.toml</code>, a <code>## [0.3.0]</code> section at the top of <code>CHANGELOG.md</code>, one commit, <code>git push</code>, then <code>git tag -a reportcard-v0.3.0 -m "reportcard 0.3.0"</code> and <code>git push origin reportcard-v0.3.0</code>. In that one commit, include the workflow file, <code>pyproject.toml</code>, <code>CHANGELOG.md</code> and <code>uv.lock</code> (run <code>(cd work/python-packages && uv lock)</code> after the version change).</details>

### "doesn't match your tags" or "also matches tags that aren't reportcard's"

<details><summary>Hint 1</summary>The tag filter is <code>- "reportcard-v*"</code>, under <code>tags:</code>, under <code>push:</code>.</details>

### "permission to make a release" or "without a token"

<details><summary>Hint 1</summary>At the left edge, above <code>jobs:</code>:
<pre>
permissions:
  contents: write
</pre>
and on the release step, lined up with its <code>run:</code>:
<pre>
        env:
          GH_TOKEN: ${{ github.token }}
</pre></details>

### "builds the course's own project" or "doesn't attach the files"

<details><summary>Hint 1</summary>Give the job <code>defaults: run: working-directory: work/python-packages</code>, so <code>uv build</code> builds reportcard into <code>work/python-packages/dist</code>, and <code>dist/*</code> on the <code>gh release create</code> line finds the files there.</details>

### "builds the package", "never creates the release" or "comes before `uv build`"

<details><summary>Hint 1</summary>The release job's steps go in this order: checkout, setup-uv, run the tests, <code>uv build</code>, then <code>gh release create</code>. Each is a step with its own <code>- </code>. The release step comes last, because it attaches the files <code>uv build</code> made.</details>

### "what looks like a real token" or "something GitHub can't fill in"

<details><summary>Hint 1</summary>Never write a real token in a file: everyone can read it. If you did, revoke it on GitHub (Settings, Developer settings, Personal access tokens). GitHub makes a token for each run. Write it exactly like this, with the braces, lined up with <code>run:</code>:
<pre>
        env:
          GH_TOKEN: ${{ github.token }}
</pre></details>

### "also runs on", "has a branches filter too" or "`tags:` is directly under `on:`"

<details><summary>Hint 1</summary>The release workflow runs for tags only. Its whole trigger is:
<pre>
on:
  push:
    tags:
      - "reportcard-v*"
</pre>
<code>tags:</code> goes under <code>push:</code>, indented 2 more spaces. Remove any other event or a <code>branches:</code> filter.</details>

### "which doesn't have a working"

<details><summary>Hint 1</summary>Your newest tag is on a commit without the workflow, so GitHub had nothing to run. Don't move the old tag: make the 0.3.0 release (Hint 2 above), with the workflow committed before you tag.</details>
