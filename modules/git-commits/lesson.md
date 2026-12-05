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

> **Secrets are different.** `git rm --cached` stops tracking a file from now
> on, but every earlier commit still contains it, and anyone who can see the
> repo can read old commits. If you ever commit a password or an API key, treat
> it as leaked: change the password or delete the key and make a new one,
> straight away. (Cleaning it out of history is possible but hard; see GitHub's
> guide *Removing sensitive data from a repository*.) The best defence is to add
> secret files to `.gitignore` **before** your first commit.

## Your project

Start the module:

```bash
uv run course start git-commits
```

You'll get three files in `work/git-commits/`: `journal.md`, `scratch.tmp` and
`quiz.yaml`.

1. **See what Git sees.** Run:

   ```bash
   git status -u
   ```

   `-u` lists every untracked file one by one. (Plain `git status` shows a new
   folder as a single line, like `work/git-commits/`, and hides the files
   inside it.) You should see both `journal.md` and `scratch.tmp`.

2. **Ignore temporary files.** Create a new file called `.gitignore` (with the
   dot at the start) inside `work/git-commits/`. In the Codespace: right-click
   the `git-commits` folder in the Explorer, choose **New File**, type
   `.gitignore` and press Enter. Put this one line in it and save:

   ```
   *.tmp
   ```

   (Or create it from the terminal in one go:
   `echo '*.tmp' > work/git-commits/.gitignore`. The `>` writes the text into
   that file, creating it if needed.)

   Run `git status -u` again: `scratch.tmp` has disappeared from the list.

3. **Commit the starter files and your `.gitignore`:**

   ```bash
   git add -A
   git commit -m "git-commits: start the module"
   ```

4. **Write your first two journal entries, one commit each.** Write each entry at the
   end of `journal.md`. An entry is a heading line (two `#` signs, a space and a
   title) and a sentence or two:

   ```markdown
   ## Day 1
   Today I learned what the staging area is for.
   ```

   Leave a blank line between entries so the file is easy to read.

   After writing **each** entry, look at the change, stage it, look again, and
   commit:

   ```bash
   git diff                                  # your new lines, with a +
   git add work/git-commits/journal.md
   git diff --staged                         # what the commit will contain
   git commit -m "journal: add day 1"
   ```

   Every entry commit's message starts with `journal: `. Each must add exactly
   one entry. If one goes wrong, don't worry: just add another entry in its own
   commit. Three good ones are needed in total; the third comes in the next step.

5. **Choose what goes in a commit.** For your third entry, make two unrelated
   changes: write the entry in `journal.md`, **and** add a comment line to your
   `.gitignore`, such as `# Scratch files from experiments`. Now stage only the
   `.gitignore`:

   ```bash
   git add work/git-commits/.gitignore
   git status
   ```

   `git status` shows `.gitignore` under "Changes to be committed" and
   `journal.md` under "Changes not staged". Commit them separately:

   ```bash
   git commit -m "git-commits: explain the ignore rule"
   git add work/git-commits/journal.md
   git commit -m "journal: add day 3"
   ```

   This is what the staging area is for: one commit per idea.

6. Run `git log --oneline` and admire your history.

7. **Answer the quiz** in `work/git-commits/quiz.yaml`, then check:

   ```bash
   uv run course check git-commits
   ```

8. **Commit your quiz answers too, then push.** GitHub only sees what you commit
   **and** push:

   ```bash
   git add -A
   git commit -m "git-commits: answer the quiz"
   git push
   ```
