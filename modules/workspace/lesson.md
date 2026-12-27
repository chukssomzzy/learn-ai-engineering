# Module 0: Your workspace

> Reading this in your Codespace? Right-click `lesson.md` in the Explorer and
> choose **Open Preview** to see it formatted, with pictures and working
> links.

Welcome! By the end of this module you'll have your own copy of the course,
a coding workspace in your browser, and your first piece of work saved on GitHub.

You don't need to install anything. You don't need to have coded before.

## What you're looking at

**A repository** (a "repo") is a project folder that Git tracks. Git remembers
every saved version of every file, so you can always see what changed and go
back. GitHub is a website that stores repositories online.

When you clicked **Use this template**, GitHub made *your own* repository with a
copy of this course. It's yours: you can change anything, and nobody else's work
is affected.

## Your Codespace

A **Codespace** is a computer in the cloud with everything already installed:
Python, Git, and this course's tools. It opens in your browser and looks like
the VS Code editor.

![A tiny explorer in a green hooded cloak climbs a rope ladder from a young glowing tree up to a cosy hut on a small cloud, where the lamp is lit and the tools already hang on the wall, while a path winds away towards a far-off lantern tree, workshop, tower and lighthouse: your Codespace is a ready-made workshop in the cloud, reached from your own repo, and the whole course lies ahead.](images/a-workshop-on-a-cloud.webp)

To open it: on your repo's page, click **Code → Codespaces → Create codespace on main**.

Coming back later? Open your repo's page, click **Code → Codespaces** and click
your Codespace's name (or go to github.com/codespaces). Only use **Create
codespace** the first time: a new one starts without any work you didn't push.

You'll see three areas:

- **Explorer** (left): the files in your repo.
- **Editor** (middle): where files open.
- **Terminal** (bottom): where you type commands. If it's hidden, press
  Ctrl+` (the backtick key, usually left of 1), or click the ☰ menu icon at the
  top left → **Terminal → New Terminal**.

> **Always push before you stop.** Your free Codespaces time is limited each
> month (GitHub shows your usage under **Settings → Billing**). When you stop
> working, push your work, then close the tab; GitHub stops the Codespace after a
> while. To stop it straight away, use **Code → Codespaces → ⋯ → Stop codespace**.
> A Codespace you don't use for 30 days is **deleted**, along with anything you
> didn't push. Pushed work is safe on GitHub forever.

## The terminal

The terminal lets you run commands by typing them and pressing Enter.
Try this one:

```bash
uv run course status
```

`uv run` runs a tool from this project, and `course status` lists every module
and tells you what to do next. You'll use three course commands all the time:

| Command | What it does |
|---|---|
| `uv run course status` | Shows your progress and what's next |
| `uv run course start <module>` | Starts a module: creates your files in `work/<module>/` |
| `uv run course check` | Checks your quiz and project, in a few seconds |

## Where your work goes

The course has two kinds of folders:

- `modules/` holds the **course**: lessons, quizzes and tests. **Don't edit these.**
  When the course gets updated, these folders are replaced.
- `work/` holds **your** work. Each module gets its own folder, like
  `work/workspace/`. **This is the only place you edit.**

## Saving your work: commit and push

Editing a file changes it on the Codespace's disk, but Git hasn't recorded it
yet. Saving a version with Git takes two steps:

1. **Commit**: record a snapshot of your changes in your repo's history, with a
   short message saying what you did. A commit lives in your Codespace until you
   push it.
2. **Push**: send your commits to GitHub, so they're stored online and the
   course's automatic checks run.

In the terminal that looks like this (you'll learn exactly what each part does
in the next module):

```bash
git add -A
git commit -m "Say hello"
git push
```

If you change files on the GitHub website too, your Codespace falls behind and
`git push` is rejected. Bring the new commits down first, then push again:

```bash
git pull --rebase
git push
```

You can also use the **Source Control** panel on the left (the icon with three
dots joined by lines): type a message, click **Commit**, then **Sync Changes**.

## Automatic checks (GitHub Actions)

Every time you push, GitHub runs this course's checks on your work. This is
called **GitHub Actions**. Open the **Actions** tab on your repo's page to see the
results:

- ✅ green tick: everything you've started is complete.
- ❌ red cross: something you've started **isn't finished yet**. It doesn't mean
  you broke anything. Run `uv run course check` in your Codespace to see exactly
  what's left, with hints.

You don't have to wait for GitHub: `uv run course check` runs the same checks in
your Codespace in seconds. Push when you're happy.

## Your project

Your project is a short **profile** of you, saved in your own repo. You'll build
it in three small tasks, each on top of the one before. Tasks 1 and 2 complete
the module. Task 3 is optional.

First, start the module. In the terminal, run:

```bash
uv run course start workspace
```

This creates the folder `work/workspace/` with two files: `hello.md` (your
profile) and `quiz.yaml` (the quiz). Open `work/workspace/quiz.yaml` from the
Explorer. Write each answer after the colon, like `q1: a`, and save the file
(Ctrl+S, or Cmd+S on a Mac; or ☰ → **File → Save**). Then check it:

```bash
uv run course check workspace
```

Wrong answers come with a link to the section to re-read, like
`lesson.md#the-terminal`: the part after `#` names the heading in this lesson
(here, "The terminal"). The tasks below are checked once the quiz passes, so do
this first. When it passes, you'll see a red ✗ next to each task: that only
means you haven't done it yet.

From your first check, you'll also see a yellow **⚠ Not committed yet** note
listing `hello.md` and `quiz.yaml`. That's expected: Task 1 commits them.

### Task 1: Link the course to your repo

1. Run:

   ```bash
   uv run course init
   ```

   You should see `✓ This copy of the course belongs to ...` with your GitHub
   name and repo. It wrote your repo's name into `course.toml` and added your
   personal progress card to `README.md`.

   If it says it couldn't work out your repo name, give it yourself. Your repo
   name is at the top of your repo's page on GitHub, like
   `ada/learn-ai-engineering`:

   ```bash
   uv run course init --repo ada/learn-ai-engineering
   ```

   (with your own name, not `ada`).

2. Commit. Both Task 1 checks read your last **commit**, not just your saved
   files, so this step matters:

   ```bash
   git add -A
   git commit -m "Link the course to my repo"
   ```

   `git add -A` picks up every change: `course.toml`, `README.md` and your new
   `work/workspace/` folder.

3. Check:

   ```bash
   uv run course check workspace
   ```

   You should see `✓ Task 1: Link the course to your repo`.

### Task 2: Introduce yourself

1. In the Explorer, open `work`, then `workspace`, then click `hello.md`.
2. Replace every `___` (three underscores) with your own words. For example,
   `My name is ___.` becomes `My name is Ada.`
3. Save the file: Ctrl+S (Cmd+S on a Mac), or ☰ → **File → Save**.
4. Check:

   ```bash
   uv run course check workspace
   ```

   `course check` looks in two places: some checks read your saved file,
   others read your last commit. GitHub only sees commits you've pushed.

   - `hello.md has no blanks left` reads your **saved** file, so it now has a ✓.
   - `Your introduction is committed` reads your **last commit**, so it doesn't
     have a ✓ yet: you've saved the file, but Git hasn't recorded it. The yellow
     **⚠ Not committed yet** note under the checks lists `hello.md` for the same
     reason.

5. Commit:

   ```bash
   git add -A
   git commit -m "Say hello"
   ```

6. Check again. Task 2 has a ✓ and you'll see **Module complete**. Task 3
   still shows a ✗: it's the optional stretch below, not a mistake.

   If something's not right yet, fix it, save, commit again, and re-check.
   Extra commits are fine.

7. Push, so your work is on GitHub:

   ```bash
   git push
   ```

8. Open the **Actions** tab on your repo's page and watch your check go green.
   Then open your repo's front page: your progress card shows 1 module complete
   (it can take a minute to appear).

### Task 3: Add your goals in a second commit

*Optional.* This is the edit → save → commit → push loop again, on its own,
because you'll do it many times a day from now on. Your goals must go in a
**new** commit, after Task 2's.

1. Open `work/workspace/hello.md` again. At the very end, add a blank line, then
   a `## My goals` heading with a goal or two under it, each on a line starting
   with `- `:

   ```markdown
   ## My goals

   - Understand how AI apps work
   - Build a chatbot that answers questions about my notes
   ```

   Write your own goals. In Markdown, a line starting with `## ` is a heading
   and a line starting with `- ` is a list item.

2. Save the file, then check:

   ```bash
   uv run course check workspace
   ```

   The `My goals` check reads your saved file, so it passes now. The other two
   Task 3 checks read your commits, so Task 3 still has a ✗ until you commit.

3. Commit and check again:

   ```bash
   git add -A
   git commit -m "Add my goals"
   uv run course check workspace
   ```

   You should see `✓ Task 3 (optional): Add your goals in a second commit`.
   Optional tasks earn a ⭐ on your progress page.

4. Push:

   ```bash
   git push
   ```

Stuck on any task? Hints, from gentle to explicit, are in
`modules/workspace/hints.md`.

## What you built

![The same cloud hut later on: the explorer at the cloud's edge winds an empty rope back up, and on the young tree below hang three lanterns, the old one that was there at the start and two new ones with ribbons, ringed by green fireflies: the commits you made in your Codespace now hang in your own repo on GitHub, checked and safe, whatever becomes of the cloud.](images/what-you-built.webp)

Your profile, `hello.md`, in a repo that is really yours. The lantern at the
bottom was on the tree when you arrived: your copy of the course. The two
above it are your commits, "Link the course to my repo" and "Say hello", each
with its message tied on like a ribbon (if you did Task 3, picture a third,
"Add my goals"). You made them up in the hut, your Codespace, and they reached
the tree, your repo on GitHub, when you pushed. The green fireflies are the
tick on your **Actions** tab. A cloud is only a cloud: one day the hut may
drift off, and that's fine, because everything you want to keep hangs on the
tree.

**Something to think about:** in this module "saved" meant three different
things: saved in the file, committed, and pushed. Most apps you've used have
one Save button, or none at all: every keystroke is kept as you type. Why
might people who build software want to choose those moments themselves,
instead of having every keystroke go straight to GitHub? Think of something
you once typed and were glad nobody else ever saw.
