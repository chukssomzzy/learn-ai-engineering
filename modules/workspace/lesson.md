# Module 0: Your workspace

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

To open it: on your repo's page, click **Code → Codespaces → Create codespace on main**.

You'll see three areas:

- **Explorer** (left): the files in your repo.
- **Editor** (middle): where files open.
- **Terminal** (bottom): where you type commands. If it's hidden, use the menu:
  **Terminal → New Terminal**.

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

1. Link this copy of the course to your GitHub account:

   ```bash
   uv run course init
   ```

   This writes your repo's name into `course.toml` and adds your personal
   progress card to the `README.md`.

2. Start this module:

   ```bash
   uv run course start workspace
   ```

3. Open `work/workspace/hello.md` and replace every `___` with your own words.

4. Answer the quiz in `work/workspace/quiz.yaml` (it opens like any file).

5. Commit your work. This module's project checks read what's **committed**, so
   commit before checking:

   ```bash
   git add -A
   git commit -m "Complete the workspace module"
   ```

6. Check your work:

   ```bash
   uv run course check
   ```

   If something's not right yet, fix it, commit again, and re-check. Extra
   commits are fine.

7. When everything passes, push:

   ```bash
   git push
   ```

8. Open the **Actions** tab on GitHub and watch your check go green. Then open
   your repo's front page: your progress card shows 1 module complete.
