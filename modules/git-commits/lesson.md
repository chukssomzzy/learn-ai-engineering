# Commits and history

In Module 0 you ran `git add`, `git commit` and `git push` without knowing exactly
what they did. Now you'll find out, and you'll learn to read your project's history.

## Three places your changes live

Git keeps your work in three places:

1. **Working folder.** The files you see and edit.
2. **Staging area** (also called the *index*). The changes you've *chosen* to put
   in your next commit.
3. **History.** The commits Git has recorded, oldest to newest.

```
 edit files  ──git add──►  staging area  ──git commit──►  history
```

Why have a staging area at all? It lets you choose. If you fixed a typo *and*
started a new feature, you can stage and commit them separately, so each commit
does one thing.

## Seeing what's going on: status and diff

`git status` is the command you'll run most. It tells you:

- which files have changed but aren't staged (red),
- which changes are staged and ready to commit (green),
- which files are new and untracked.

`git diff` shows the exact lines you changed and haven't staged yet. Lines
starting with `+` were added; `-` were removed. `git diff --staged` shows what's
staged, which is what your next commit will contain.

## Making a commit

```bash
git add work/git-commits/journal.md     # stage one file
git commit -m "journal: first entry"    # record the staged changes
```

`git add -A` stages **every** change in the repo. It's handy, but look at
`git status` first so you don't commit something you didn't mean to.

A commit records:
- a snapshot of the staged files,
- your name and email, and the date,
- a **message**,
- a link to the commit before it (its *parent*), which is how history forms a chain.

Each commit gets an ID (a *hash*) like `3f9a2c1…`. You usually only need the
first 7 characters.

## Good commit messages

A commit message is a note to your future self and your teammates. Good ones:

- Start with a short summary of **what** changed, under about 50 characters.
- Use a consistent style. Many teams start with the area they changed, like
  `journal: add day 2` or `docs: fix typo in README`.
- Make one commit per idea. "Add login page and fix footer and rename variables"
  should be three commits.

## Reading history: git log

```bash
git log                      # full history, newest first (press q to quit)
git log --oneline            # one line per commit
git log --oneline -- work/git-commits/journal.md   # only commits that touched this file
git show <hash>              # what one commit changed
```

## Ignoring files: .gitignore

Some files should never be committed: temporary files, passwords, things your
tools generate. List them in a file called `.gitignore`, one pattern per line:

```
# Lines starting with # are comments.
# Ignore any file ending in .tmp:
*.tmp
# Ignore this exact file:
secrets.txt
```

Comments must be on their own line. `*.tmp  # temp files` would look for a file
literally named that, and ignore nothing.

A `.gitignore` applies to its own folder and every folder below it. Ignored
files don't show up in `git status`, and `git add -A` skips them.

`.gitignore` only affects files Git isn't already tracking. If you've already
committed a file, stop tracking it (without deleting it from disk) with:

```bash
git rm --cached path/to/file
```

## Your project

Start the module:

```bash
uv run course start git-commits
```

You'll get `work/git-commits/journal.md` and `work/git-commits/scratch.tmp`.

1. **Ignore temporary files first.** Create `work/git-commits/.gitignore`
   containing a pattern that ignores every `.tmp` file. Run `git status`:
   `scratch.tmp` should disappear from the list.
2. Commit the starter files and your `.gitignore` with any message you like.
3. **Write three journal entries, one commit each.** Each entry is a heading
   followed by a sentence or two:

   ```markdown
   ## Day 1
   Today I learned what the staging area is for.
   ```

   After writing each entry, commit it on its own, with a message starting
   `journal: `, for example `journal: add day 1`.
4. Run `git log --oneline` and admire your history.
5. Answer the quiz in `work/git-commits/quiz.yaml`.
6. `uv run course check git-commits`, then push.
