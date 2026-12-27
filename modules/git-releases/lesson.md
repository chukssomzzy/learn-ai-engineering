# Tags, releases and CI

In *Modules, packages and uv* you turned the report-card tools into a package,
`reportcard`. It works on your computer. Now you'll **ship** it, the way real
projects do:

- GitHub runs its tests every time you push, so a mistake can't sneak in
  unnoticed. That's **CI**, short for *continuous integration*.
- You give each release a **version number** that tells users what kind of
  change to expect.
- You mark the exact commit of each release with a **tag**.
- You write down what changed in a **changelog**.
- And, optionally, GitHub builds the package and publishes a **release** by
  itself whenever you push a tag.

Start the module now, so your files are ready while you read:

```bash
uv run course start git-releases
```

## Before you start

This module works on the package you built in *Modules, packages and uv*
(`python-packages`), in `work/python-packages`. Its required tasks must be
done, so check it first:

```bash
uv run course check python-packages
```

If Tasks 1 to 5 aren't green, finish them first. If the check says
`Not started`, run `uv run course start python-packages` and do that
module's lesson first.

### No tests yet?

CI runs your package's tests, so the package needs some. They were the
optional Task 6 of *Modules, packages and uv*. If you skipped it, do it now:
make the folder `work/python-packages/tests` and, in it, the file
`test_reportcard.py`:

```python
from reportcard import grade, initials, report_line


def test_initials_of_two_names():
    assert initials("Grace Hopper") == "G.H."


def test_90_is_an_a():
    assert grade(90) == "A"


def test_89_is_a_b():
    assert grade(89) == "B"


def test_report_line():
    assert report_line("Grace Hopper", 85) == "Grace Hopper (G.H.): 85, grade B"
```

Then add these lines to the end of `work/python-packages/pyproject.toml`, so
pytest can find `reportcard` (that module's Task 6 explains why):

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
```

### One exception to "only edit inside work/"

Until now, every file you made was inside `work/`. GitHub only reads
workflow files (you'll meet them below) from one folder, `.github/workflows`,
at the top of the course. So in this module you'll add files there too.

That folder already holds three files of the course's own: `check.yml`,
`platform.yml` and `release-please.yml`. **Never edit those three.**
`uv run course upgrade` replaces them with new versions, and your changes
would be gone. Add files of your own next to them: the course never touches
those.

## Versions: semantic versioning

A version number tells your users what to expect. The most common system is
**semantic versioning**, or **semver** for short. A version is three numbers
with dots between them:

```
MAJOR.MINOR.PATCH        for example 1.4.2
```

When you release, you bump **one** of them, depending on what changed for
the people who use your package:

| What changed | Bump | 1.4.2 becomes |
|---|---|---|
| You fixed a bug, and nothing else changed | PATCH | 1.4.3 |
| You added something new, and old code still works | MINOR | 1.5.0 |
| You changed or removed something, so some old code breaks | MAJOR | 2.0.0 |

When you bump a number, the numbers to its right go back to 0: 1.4.2 becomes
1.5.0, not 1.5.2.

The numbers are compared one by one, as numbers: 0.10.0 is newer than 0.9.0,
because 10 is more than 9.

**Versions starting with 0** mean the project is young, and anything may
still change. While the major number is 0, most projects bump the minor
number for new things (0.1.0 to 0.2.0) and the patch number for fixes (0.2.0
to 0.2.1). Your `reportcard` is at 0.1.0: the number you typed into
`pyproject.toml` in Task 5 of *Modules, packages and uv*.

The version in `pyproject.toml` is only the numbers: `version = "0.2.0"`,
never `"v0.2.0"`. The `v` belongs in a tag's name, as you'll see next.

## Tags: names for releases

A **tag** is a name for one commit. A branch moves forward every time you
commit; a tag stays on its commit forever. That's what a release needs: "0.2.0
is *this* commit", today and in a year.

![Low on a great glowing tree trunk, one glass lantern in a long column carries a small coral crystal, with ivy grown around it and a bird nesting beside it, while far above an explorer hangs a new lantern next to the blank brass signpost, the way a tag stays on its commit for good while the branch moves on with every new commit.](images/a-tag-stays-put.webp)

You may have met tags in the capstone: `git tag v1.0` names the commit you're
on, and `git tag` lists your tags.

### Lightweight and annotated tags

Git has two kinds of tag:

- A **lightweight** tag is a bare label: just a name pointing at a commit.
  `git tag v1.0` makes one.
- An **annotated** tag is a small object of its own. It stores who made the
  tag (the **tagger**), when, and a message. `git tag -a` makes one, and `-m`
  gives the message:

```bash
git tag -a reportcard-v0.2.0 -m "reportcard 0.2.0"
```

**Read, don't type yet:** you'll make this tag in Task 3.

Releases use annotated tags. They record who released what, and when, and
tools treat them as releases: `git describe` (below) only looks at annotated
tags unless you tell it otherwise.

Without `-m`, `git tag -a` opens an editor for the message, like `git commit`
does without `-m`. Always give `-m`.

To look at your tags:

```bash
git tag -n                       # list tags, with the first line of their message
git show reportcard-v0.2.0       # the tag (tagger, date, message), then its commit
git cat-file -t reportcard-v0.2.0
```

The last one says what the name points at: `tag` for an annotated tag (a tag
object), `commit` for a lightweight one (straight at the commit).

### Pushing tags

`git push` **doesn't send tags**. Push a tag by its name:

```bash
git push origin reportcard-v0.2.0
```

Then see the tags GitHub has:

```bash
git ls-remote --tags origin
```

For an annotated tag, it lists two lines: the tag itself, and the same name
with `^{}` after it, which is the commit the tag points at.

`git push --tags` pushes **every** tag you have at once, including any you
made by mistake. Push tags by name, one at a time: you always know what you
sent.

### Fixing a tag

A tag is only a label, so fixing one never changes a commit. To move a tag,
or to turn a lightweight one into an annotated one, delete it and make it
again:

```bash
git tag -d reportcard-v0.2.0                                    # delete it here
git tag -a reportcard-v0.2.0 -m "reportcard 0.2.0" 1a2b3c4      # make it again, on commit 1a2b3c4
```

The last word is the commit to tag (copy its hash from `git log --oneline`).
Leave it out to tag the commit you're on.

If you had already pushed it, GitHub still has the old one, and a plain push
is refused, because the tag already exists there. Delete it on GitHub first,
then push the new one:

```bash
git push origin --delete reportcard-v0.2.0
git push origin reportcard-v0.2.0
```

On a real project, think twice before you move a tag that's been pushed:
someone may have downloaded that release already. Projects usually release a
new version (0.2.1) instead. In this course, moving it is fine.

### Tags in a monorepo

Your course repository holds many projects: one folder per module in
`work/`. A repository that holds many projects is called a **monorepo**.

In a repository with one project, tags are just versions: `v0.2.0`. In a
monorepo, that's ambiguous: version 0.2.0 of *which* project? So each
project's tags start with its name:

```
reportcard-v0.2.0      reportcard, version 0.2.0
reportcard-v0.3.0      reportcard, version 0.3.0
```

There's a second reason here. The course itself has releases, and they're
tagged `v0.6.0` and so on, in the official course repository (your
`course.toml` says which one you're on). Your package's tags must never be
mistaken for the course's.

So your tags are named `reportcard-v` and then the version: all lowercase, a
hyphen, a `v`, three numbers. The checks only accept that form.

### git describe

`git describe` names the commit you're on after the nearest annotated tag
before it:

```bash
git describe --match "reportcard-v*"
```

**Read, don't type yet:** it needs your tag from Task 3. On the tagged commit
itself, it prints just the tag's name. Later, after more commits, it prints
something like:

```
reportcard-v0.2.0-3-g1a2b3c4
```

That reads: 3 commits after `reportcard-v0.2.0`, at the commit whose hash
starts `1a2b3c4` (the `g` in front stands for Git). `--match` makes it look
only at tags whose names fit the pattern: `*` stands for anything, so
`reportcard-v*` is every reportcard tag. Without an annotated tag to find,
`git describe` stops with an error.

## A changelog

A **changelog** is a file that lists what changed in each version, newest
first, so users can see what a new version brings without reading every
commit. It's usually called `CHANGELOG.md` and sits next to `pyproject.toml`.

A common format is **Keep a Changelog** (keepachangelog.com). Yours will look
like this:

```markdown
# Changelog

All notable changes to reportcard are written down here.
The format is based on Keep a Changelog, and reportcard uses Semantic Versioning.

## [Unreleased]

## [0.2.0] - 2026-12-08

### Added

- Tests for grade(), initials() and report_line().
- A GitHub Actions workflow that runs the tests on every push.
```

The rules:

- Each version gets a heading with **two** `#`: the version in square
  brackets, a dash, and the release date written year-month-day:
  `## [0.2.0] - 2026-12-08`. Use the day you release it.
- Newest version first, at the top.
- Under each version, the changes are grouped by kind, with **three** `#`.
  There are six kinds: `### Added`, `### Changed`, `### Deprecated` (still
  there, but going away soon), `### Removed`, `### Fixed` and
  `### Security`. Use only the ones you need.
- Each change is one line starting with `- `, written for a person who uses
  the package, not for the computer.
- `## [Unreleased]` at the top collects changes made since the last release.
  When you release, they move into a new version's section. It may be empty.

Don't confuse it with the `CHANGELOG.md` at the top of the course: that one
is the course's own, and `uv run course upgrade` replaces it. Yours goes in
`work/python-packages/`.

## GitHub Actions

**GitHub Actions** runs commands for you on GitHub's computers when something
happens in your repository, like a push. You've seen it already: the *Course
check* that grades your work on every push is a GitHub Actions workflow,
`.github/workflows/check.yml`.

A few words you'll need:

- A **workflow** is one automated process, written in a file in
  `.github/workflows`.
- A **trigger** is the event that starts it, like a push.
- A **run** is one time it ran. Each push can start a new run.
- A **runner** is the computer it runs on: a fresh, empty machine that
  GitHub lends you for that run, then throws away.

![On the bare island tree that stands for GitHub, a bird folded from a fresh sheet of paper peers into the newest lantern to check its garden while a teal lamp glows on the dock, used sheets drift away and the explorer is already rowing home, the way every push starts a run on a fresh runner that tests your code, shows the result and is thrown away.](images/a-fresh-bird-for-every-push.webp)

Workflow files are written in YAML, so that comes first.

### YAML in five minutes

**YAML** is a format for settings, like TOML. You've edited YAML already:
every `quiz.yaml` is one. It has three building blocks:

```yaml
name: reportcard tests            # a key, a colon and a space, then its value

defaults:                         # a key that ends in a colon holds a block:
  run:                            #   everything indented under it belongs to it
    working-directory: work/python-packages

paths:                            # a list: one item per line,
  - "work/python-packages/**"     #   each starting with a dash and a space
  - ".github/workflows/reportcard-tests.yml"
```

The rules that trip people up:

- **Indentation is the structure.** Lines at the same level start in exactly
  the same column. Use 2 spaces per level. **Never tabs**: YAML refuses them.
- After a colon comes a space: `name: reportcard`, not `name:reportcard`.
- `#` starts a comment, to the end of the line.
- Text can be written without quotes. Put text that starts with `*`, or
  holds `: ` or ` #`, in double quotes, like the paths above.

### A workflow file

Here's the workflow you'll write in Task 1. It runs your package's tests:

```yaml
name: reportcard tests

on:
  push:
    paths:
      - "work/python-packages/**"
      - ".github/workflows/reportcard-tests.yml"
  pull_request:
    paths:
      - "work/python-packages/**"
      - ".github/workflows/reportcard-tests.yml"

jobs:
  test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-packages
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
      - name: Run the tests
        run: uv run pytest
```

It goes in `.github/workflows/reportcard-tests.yml`. GitHub only reads files
that are in **that folder**, at the top of the repository (not in
`work/python-packages/.github/`), and whose names end in **`.yml`** or
**`.yaml`**. Anything else, it ignores, without a word.

From the top:

- `name:` is what the Actions tab shows for it.
- `on:` says when it runs (next section).
- `jobs:` holds the work. This workflow has one job, called `test` (you pick
  the name).
- `runs-on: ubuntu-latest` asks for a runner with Linux on it.
- `defaults:` sets where the commands run (see *Where the commands run*).
- `steps:` is the list of things the job does, in order.

### Triggers: on

`on:` lists the events that start the workflow:

- `push`: someone pushed commits (or a tag, see below).
- `pull_request`: a pull request was opened, or got new commits.
- `workflow_dispatch`: a **Run workflow** button on the Actions tab, to start
  it by hand.

Each event can have **filters** under it, which make it run only sometimes:

```yaml
on:
  push:
    branches:
      - main               # only pushes to main
    tags:
      - "reportcard-v*"    # only pushes of tags whose names fit the pattern
    paths:
      - "work/python-packages/**"   # only pushes that change these files
```

**Read, don't type:** this example only shows the filters. You won't use
them all at once.

Filters work like this:

- With **no** filter, `push` runs for every push: commits to any branch, and
  tags.
- With `branches:` only, it runs only for pushes of commits to those
  branches, never for tags. With `tags:` only, it runs only when a matching
  tag is pushed, never for commits.
- With `paths:`, it runs only if the push changes at least one file that
  matches. (Pushing a tag isn't checked against `paths:`: a workflow with
  only `paths:` and no `tags:` runs for **every** tag you push.)
- A filter goes **under its event**, indented 2 more spaces. Directly under
  `on:`, GitHub thinks `paths:` is an event, and refuses the file.

Patterns: `*` matches anything **except** a `/`, so it never goes into a
subfolder. `**` matches anything, `/` included. So
`work/python-packages/**` is "every file in `work/python-packages`, at any
depth", while `work/python-packages/*` misses `reportcard/grades.py`. A
pattern starts at the top of the repository, with no `./` or `/` in front.

### Only when the package changes: paths

Your repository holds many projects. Without a filter, the tests of
`reportcard` would run on every push, even one that only changes your quiz
answers for another module. `paths:` makes the workflow run only when the
package (or the workflow file itself) changes:

```yaml
    paths:
      - "work/python-packages/**"
      - ".github/workflows/reportcard-tests.yml"
```

The second line matters the first time: the push that adds the workflow
changes only the workflow file. Without that line, it wouldn't run until you
next changed the package.

`pull_request` gets the same filter, so a pull request that changes the
package runs the tests too.

### Jobs and steps

A **job** is a list of steps that run one after the other on one runner.
Each item in `steps:` starts with `- `, and is one of two kinds:

```yaml
    steps:
      - uses: actions/checkout@v7      # an action
      - name: Run the tests            # a command
        run: uv run pytest
```

`name:` is optional: it's the step's title in the Actions tab. A step's keys
line up under each other: `run:` starts in the same column as `name:`.

If one step fails (a command ends with an exit code that isn't 0, like
pytest with a failing test), the job stops there and the run is marked
failed: a red ✗.

### uses and run

- **`run:`** runs commands in a terminal (a shell) on the runner, like the
  ones you type in your Codespace.
- **`uses:`** runs an **action**: a ready-made step someone else wrote and
  shared on GitHub. After the `@` comes the version of the action to use:
  `@v7`. Without it, GitHub refuses the file. `with:` passes settings to an
  action.

A step has one or the other, never both. And only `run:` steps can be told
which folder to start in (see *Where the commands run*): an action always
starts at the top of the repository.

Two actions every job of yours needs, as its first two steps:

- **`actions/checkout@v7`** copies your repository onto the runner. The
  runner starts **empty**: without this step, your files aren't there at all.
- **`astral-sh/setup-uv@v7`** installs uv, so the steps after it can use
  `uv` just as you do in your Codespace.

Then `run: uv run pytest` runs your tests, as you would in your Codespace.

The number after the `@` is a **major version** of the action. Authors
publish new ones from time to time, and old ones can start to print warnings
on the Actions tab, like "Node.js 20 actions are deprecated". If you see one,
look up the action on GitHub (its page says which version is newest) and
change the number. An action is code someone else wrote, and it runs with
access to your repository, so only use actions from people you trust. These
two come from GitHub itself and from Astral, the makers of uv.

There's one more thing the runner doesn't have: pytest. In your Codespace,
pytest came with the course's own environment. On GitHub, `uv run pytest` in
your package's folder uses **your package's** environment, which has only
what its `pyproject.toml` asks for. So the package has to ask for pytest, as
a dev dependency (see *uv init, uv add, uv run* in *Modules, packages and
uv*). You'll add it in Task 1. Without it, the step fails with
``Failed to spawn: `pytest` ``.

### Where the commands run: working-directory

`run:` commands start in the **top folder** of the repository, like a
terminal in your Codespace that you haven't `cd`-ed anywhere. From there,
`uv run pytest` would use the course's own project, not yours, and run the
course's tests.

`working-directory:` says where a `run:` step starts instead. Set it for
every `run:` step of a job with `defaults:`:

```yaml
  test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-packages
```

Or for one step, in that step:

```yaml
      - name: Run the tests
        run: uv run pytest
        working-directory: work/python-packages
```

`working-directory` is only for `run:` steps. A `uses:` step always starts in
the top folder, so any path you give an action starts from there.

### Seeing it run

After you push a workflow file, open your repository on GitHub and click the
**Actions** tab. Each run is a line: click it, then the job's name, and you
see every step, with what it printed. A yellow dot means it's running,
a green ✓ that it passed, a red ✗ that a step failed. The ✓ or ✗ also shows
next to the commit on the **Code** tab.

You'll see two workflows run for a push that changes the package: *Course
check* (the course's) and *reportcard tests* (yours).

The checks of this module can't see GitHub's runs: they read your workflow
file instead, and check it has everything a run needs. So watching the run go
green is for you, and it's worth doing.

### When a workflow is wrong

- **A step fails** (red ✗): click the run and the step. Its output ends with
  the error, as in your terminal.
- **GitHub can't read the file**: the Actions tab shows the run as failed at
  once, with "Invalid workflow file" and the line it couldn't read. Usually
  it's the indentation, or a key in the wrong place.
- **Nothing runs at all**: the file isn't in `.github/workflows` at the top,
  or its name doesn't end in `.yml`, or your push didn't match its `paths:`.

`uv run course check git-releases` reads your file the same way GitHub does,
and explains what it finds, before you push.

## Releases built from a tag

On GitHub, a **release** is a page for one version: its tag, some notes, and
files to download. The **Releases** section of your repository lists them
(on the right of the **Code** tab). A workflow can make one for you whenever
you push a tag. You'll write that workflow in the optional Task 4.

### Building the package: uv build

To share a package, you **build** it: turn the folder into files an
installer can use. `uv build` makes two, in a folder called `dist` (for
"distribution"):

- a **wheel**, `reportcard-0.1.0-py3-none-any.whl`: ready to install;
- a **source distribution**, `reportcard-0.1.0.tar.gz`: the source code,
  packed up.

The version in the names comes from `pyproject.toml`. Yours says `0.1.0`
now, so that's what you'll see. After Task 2 bumps it to `0.2.0`, the same
command makes `reportcard-0.2.0` files. Try it now, in the package's folder:

```bash
(cd work/python-packages && uv build)
ls work/python-packages/dist
```

(The first time, uv may download hatchling.) `uv build` also puts a
`.gitignore` in `dist` that tells Git to ignore the whole folder, so `git add
-A` won't commit the files: they're made fresh for each release.

Run it in the package's folder. In the top folder of the course, `uv build`
builds the course itself.

### A GitHub release

The `gh` command (GitHub's own command-line tool) is on every runner, and it
can make a release:

```bash
gh release create "$GITHUB_REF_NAME" dist/* --title "$GITHUB_REF_NAME" --notes "See CHANGELOG.md for what changed."
```

**Read, don't type:** this runs inside a workflow, not in your Codespace.

- `gh release create <tag>` makes a release for that tag.
- `$GITHUB_REF_NAME` is filled in by GitHub, on the runner: it's the name of
  the tag (or branch) that started the run, like `reportcard-v0.3.0`.
- `dist/*` attaches every file in `dist`: the files `uv build` made.
- `--title` and `--notes` are the release's title and text.

### Permissions and the token

To make a release, `gh` must log in to GitHub. Every run gets a **token** for
that: a password GitHub makes for this one run, and throws away after.
Workflows reach it as `${{ github.token }}`. GitHub fills in anything
written `${{ ... }}` before the step runs. `gh` looks for the token in an
**environment variable** called `GH_TOKEN`. An environment variable is a
named setting that a program can read when it runs. The step sets it with
`env:`:

```yaml
      - name: Create the GitHub release
        run: gh release create "$GITHUB_REF_NAME" dist/* --title "$GITHUB_REF_NAME" --notes "See CHANGELOG.md for what changed."
        env:
          GH_TOKEN: ${{ github.token }}
```

In a new repository, the token can only **read** your repository unless a
workflow asks for more. Making a release writes to it, so the workflow asks,
at the top of the file:

```yaml
permissions:
  contents: write
```

Never write a real password or key into a workflow file: everyone can read
it. GitHub's token is safe because GitHub fills it in at run time.

Here's the whole release workflow (Task 4):

```yaml
name: reportcard release

on:
  push:
    tags:
      - "reportcard-v*"

permissions:
  contents: write

jobs:
  release:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-packages
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
      - name: Run the tests
        run: uv run pytest
      - name: Build the package
        run: uv build
      - name: Create the GitHub release
        run: gh release create "$GITHUB_REF_NAME" dist/* --title "$GITHUB_REF_NAME" --notes "See CHANGELOG.md for what changed."
        env:
          GH_TOKEN: ${{ github.token }}
```

It runs only when a tag starting `reportcard-v` is pushed, tests the package
once more, builds it, and makes the release with the files.

One thing to know: when you push a tag, GitHub runs the workflow files **as
they are in the tagged commit**. A tag on a commit from before the workflow
existed starts nothing. So the release workflow only works for releases you
tag after you've committed it.

## Your project

You'll ship `reportcard`: test it on every push, release version 0.2.0 with
a changelog and an annotated tag, and (optionally) let GitHub publish your
releases by itself.

You started the module at the top of this lesson. (If not, run
`uv run course start git-releases` now.) Your files are in
`work/python-packages` and `.github/workflows`; `work/git-releases` only
holds your quiz.

**First, the quiz.** Answer the questions in `work/git-releases/quiz.yaml`,
then check it:

```bash
uv run course check git-releases
```

The project is only graded once the quiz passes. Wrong answers come with a
link to the section to re-read.

All the commands below run from the **course folder**, the one you run
`uv run course check` in. Check after every task:

```bash
uv run course check git-releases
```

The checks read your files, your commits and your tags. Tags and commits only
count on GitHub once they're pushed: the checks on GitHub only see what you
pushed.

### Task 1: Run the tests on every push

1. Make sure the package has tests (see *No tests yet?*), and that they pass:

   ```bash
   uv run pytest work/python-packages/tests
   ```

2. Add pytest to the package as a dev dependency, so GitHub's runner gets it
   (see *uses and run*):

   ```bash
   (cd work/python-packages && uv add --dev pytest)
   ```

   uv adds a `[dependency-groups]` table to `pyproject.toml`, writes
   `work/python-packages/uv.lock`, and installs pytest into the package's own
   `.venv` (which Git ignores). You may see the harmless
   `VIRTUAL_ENV ... will be ignored` warning from *Modules, packages and uv*.

3. Run the tests the way GitHub will, with the package's own environment:

   ```bash
   (cd work/python-packages && uv run pytest)
   ```

4. Make the file `.github/workflows/reportcard-tests.yml`. In the Explorer,
   the `.github` folder is at the top, with `workflows` inside it: right-click
   `workflows` and choose **New File...**. (Some file browsers hide folders
   that start with a dot.) Or use the terminal, from the course folder:

   ```bash
   mkdir -p .github/workflows
   code .github/workflows/reportcard-tests.yml
   ```

   `mkdir -p` makes the folder if it isn't there, and does nothing if it is.
   `code` opens the file in the editor, and the file exists once you save it.
   (If your computer says `code: command not found`, run
   `touch .github/workflows/reportcard-tests.yml` instead, then open the file
   from the Explorer.) Type in the workflow from *A workflow file*, exactly,
   spaces and all. Save it.
5. Check. Then commit everything and push:

   ```bash
   git add .github/workflows/reportcard-tests.yml work/python-packages
   git commit -m "reportcard: run the tests on every push"
   git push
   ```

6. Open the **Actions** tab on GitHub and watch *reportcard tests* run (see
   *Seeing it run*). It should end with a green ✓.

### Task 2: Prepare the release

A release is a commit: the version goes up, and the changelog says what's in
it. Your first release is 0.2.0. Since 0.1.0 the project gained new things
(tests and CI), and while the major number is 0, new things bump the minor
number (see *Versions: semantic versioning*).

1. In `work/python-packages/pyproject.toml`, change the version:

   ```toml
   version = "0.2.0"
   ```

2. Make `work/python-packages/CHANGELOG.md`, next to `pyproject.toml`, like
   the example in *A changelog*, with **today's** date in the 0.2.0 heading.
   Write your own lines about what's new; keep them under `### Added`.
   To get today's date in the right form, run `date +%F`.
3. Update the lock file. `uv.lock` records your package's own version too, so
   it's out of date now. This brings it up to date:

   ```bash
   (cd work/python-packages && uv lock)
   ```

4. Commit all three, as one release commit, and push:

   ```bash
   git add work/python-packages/pyproject.toml work/python-packages/CHANGELOG.md work/python-packages/uv.lock
   git commit -m "reportcard: release 0.2.0"
   git push
   ```

5. Check.

### Task 3: Tag the release

Name the release commit with an annotated tag, and send the tag to GitHub.

1. Make sure you're on `main`, at the release commit from Task 2:

   ```bash
   git switch main
   git log --oneline -3
   ```

   The top line is `reportcard: release 0.2.0` (unless you've committed
   since: then tag that commit by its hash, as in *Fixing a tag*).
2. Make the tag, annotated, with the package's name in front:

   ```bash
   git tag -a reportcard-v0.2.0 -m "reportcard 0.2.0"
   ```

3. Look at it:

   ```bash
   git show reportcard-v0.2.0
   git cat-file -t reportcard-v0.2.0
   git describe --match "reportcard-v*"
   ```

   `git show` starts with `tag reportcard-v0.2.0`, then the tagger, the date
   and the message, then the commit. `git cat-file -t` prints `tag`, and
   `git describe` prints the tag's name: you're right on it.
4. Push the tag, by name, and see that GitHub has it:

   ```bash
   git push origin reportcard-v0.2.0
   git ls-remote --tags origin
   ```

5. Check. On GitHub, the tag is listed under **Tags** (click the branch menu,
   or **Releases** then **Tags**).

   Pushing a tag also starts *reportcard tests* on the **Actions** tab: a tag
   push ignores `paths:` (see *Triggers: on*). That extra run is expected, and
   it should go green too.

That's every required task. If `git status` lists changes (your quiz
answers, for example), commit and push them:

```bash
git add -A
git commit -m "git-releases: update the quiz"
git push
```

### Task 4: Publish releases from tags

This task is **optional**: the module is complete without it, and finishing
it earns a ⭐ on your progress page.

Let GitHub build and publish every release for you, when you push its tag.

1. Make `.github/workflows/reportcard-release.yml` with the release workflow
   from *Permissions and the token*. Use the Explorer, as in Task 1, or the
   terminal:

   ```bash
   mkdir -p .github/workflows
   code .github/workflows/reportcard-release.yml
   ```

2. Your 0.2.0 tag is on a commit from before this workflow, so pushing it
   again wouldn't start it (see the end of *Releases built from a tag*).
   Release a new version, 0.3.0, the same way as before:
   - set `version = "0.3.0"` in `pyproject.toml`;
   - in `CHANGELOG.md`, add a `## [0.3.0] - <today>` section **above** 0.2.0,
     under `## [Unreleased]`, with `### Added` and a line like
     `- Every release on GitHub comes with the built package files.`
   - run `(cd work/python-packages && uv lock)` to update `uv.lock` to 0.3.0.
3. Check. The first two checks of Task 4 read your workflow file, so they
   pass now. The third waits for the tag.
4. Commit and push it all as one release commit, then tag it and push the
   tag:

   ```bash
   git add .github/workflows/reportcard-release.yml work/python-packages
   git commit -m "reportcard: release 0.3.0"
   git push
   git tag -a reportcard-v0.3.0 -m "reportcard 0.3.0"
   git push origin reportcard-v0.3.0
   ```

5. On the **Actions** tab, watch *reportcard release* run. (*reportcard tests*
   runs for the tag too, as in Task 3.) When it's green,
   open **Releases**: `reportcard-v0.3.0` is there, with the wheel and the
   `.tar.gz` to download.
6. Check. Then commit and push anything `git status` still lists.

## What you built

![High on your own tree the newest lantern wears a freshly set coral crystal, with the blank brass signpost still standing beside it, and far across the lake the island tree shows a matching coral light and a teal lamp on its dock, the way your release commit carries its tag, GitHub has the tag too, and your tests ran green there.](images/what-you-built.webp)

The lantern at the top is your release commit, `reportcard: release 0.2.0`.
Inside it, with the rest of the project, are the new version number and your
changelog. The coral crystal on it is the annotated tag `reportcard-v0.2.0`,
and the island tree across the water, which is GitHub, shows the same light
because you sent the tag there too. The teal lamp on the island's dock is
*reportcard tests*: when you push a change to the package, GitHub takes a
fresh runner (the paper bird), runs your tests on it, shows the result and
throws the runner away. For now the crystal and the `main` signpost share a
lantern. Your next commit carries the signpost up, and the crystal stays
where it is. If you did Task 4, a second crystal shines higher up, on the
0.3.0 commit, and GitHub built and published that release by itself.

**Something to think about:** an AI coding assistant renames `grade()` to
`letter_grade()` everywhere in reportcard because it reads better, and
updates the tests to match, so the lamp stays teal. Someone who installed
0.2.0 last month still calls `grade()`. What should your next version number
and changelog tell them, and what did the green ✓ never check?
