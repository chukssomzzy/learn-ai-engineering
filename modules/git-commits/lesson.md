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

![At the foot of a great glowing tree, an explorer picks two seedlings off a cluttered workbench into a basket, and another explorer hangs a new lantern holding a whole tiny garden at the top of a column of lanterns tied one to the next up the trunk, the way you choose changes with `git add` and record them as a commit in history.](images/three-places.webp)

The workbench is your working folder, the basket is the staging area, and each
lantern on the trunk is a commit: the whole project as it was, hung in order
and tied to the one before.

Why have a staging area at all? It lets you choose. If you fixed a typo *and*
started a new feature, you can stage and commit them separately, so each commit
does one thing.

## Seeing what's going on: status and diff

`git status` is the command you'll run most. It tells you:

- which files have changed but aren't staged (red),
- which changes are staged and ready to commit (green),
- which files are new and untracked.

`git diff` shows the exact lines you changed and haven't staged yet.
`git diff --staged` shows what's staged, which is what your next commit will
contain. Here's what either one looks like after adding an entry to a journal:

```
diff --git a/work/git-commits/journal.md b/work/git-commits/journal.md
index 1a2b3c4..5d6e7f8 100644
--- a/work/git-commits/journal.md
+++ b/work/git-commits/journal.md
@@ -1,3 +1,6 @@
 # My Git journal

 Write your entries below this line, one commit per entry.
+
+## Day 1
+Today I learned what the staging area is for.
```

The first four lines just name the file (ignore them, even though two start
with `---` and `+++`). The `@@` line says where in the file the change is.
After that, lines starting with a single `+` were added, lines starting with `-`
were removed, and lines starting with a space are unchanged context. (If the
output fills the screen, press `q` to get back to the prompt.)

## Making a commit

```bash
git add work/git-commits/journal.md     # stage one file
git commit -m "journal: first entry"    # record the staged changes
```

`git add -A` stages **every** change in the repo. It's handy, but look at
`git status` first so you don't commit something you didn't mean to.

Staged something by mistake? Unstage it before you commit:

```bash
git restore --staged work/git-commits/journal.md   # take it out of the staging area
```

Your edits stay in the file; they're just no longer staged. (`git status`
suggests this command too.)

`git add` copies the file into the staging area **as it is right now**. If you
edit it again afterwards, `git status` lists it twice: once under "Changes to be
committed" (the copy you staged) and once under "Changes not staged" (your newer
edits). Run `git add` again to stage the newer edits too.

### Staging only part of a file

`git add <file>` stages the **whole** file. Sometimes one file holds two ideas:
a typo fix at the top and a new section at the bottom. To stage only one of
them, add `-p` (short for "patch"):

```bash
git add -p work/git-commits/journal.md
```

Git splits your edits into **hunks**. A hunk is one block of changes, the same
blocks that start with an `@@` line in `git diff`. It shows you one hunk at a
time and asks a question like this (the letters in the brackets change from
hunk to hunk):

```
(1/2) Stage this hunk [y,n,q,a,d,j,J,g,/,e,p,?]?
```

Answer with one letter:

- `y`: stage this hunk.
- `n`: skip it, so it stays unstaged.
- `s`: split it into smaller hunks (only offered when it can be split).
- `q`: quit. Hunks you already answered keep their answer.
- `?`: show what every letter does.

Then run `git diff --staged` to see exactly what the next commit will hold,
commit, and stage the rest in a second commit. (`-p` only works on files Git
already tracks. A brand-new file has no earlier version to compare with, so
stage it with a plain `git add`.)

VS Code does the same. Open the file from the **Source Control** panel, select
the lines you want, right-click, and choose **Stage Selected Ranges**.

The same `-p` works the other way, to **throw away** only some of your edits:

```bash
git restore -p work/git-commits/journal.md
```

It asks the same question for each hunk, but `y` now means "discard this hunk".
Be careful: edits you throw away this way were never committed, so Git can't
bring them back. Plain `git restore <file>` throws away **all** the unstaged
edits in that file.

This is also your safety net when a tool, such as an AI coding assistant,
changes many files at once. Read `git diff` first, stage only what you
meant to keep, and discard the rest.

### What a commit records

A commit records:

- a snapshot of your whole project as it is in the staging area: every tracked
  file (a file Git already knows about), including the ones you didn't change,
  with your staged changes applied. Changes you didn't stage aren't in it.
  (`git show` displays a commit as the difference from its parent, so you only
  see what changed.)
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
- Write the summary as a command, like `add day 2` or `fix typo`, not `added` or
  `fixes`.

The summary says **what** changed. When the reason isn't obvious, add a body
that says **why**: a second `-m` adds it as a separate paragraph, after a blank
line:

```bash
git commit -m "docs: fix install command" -m "The old command failed on Windows."
```

## Reading history: git log

```bash
git log                      # full history, newest first (press q to quit)
git log --oneline            # one line per commit
git log --oneline -- work/git-commits/journal.md   # only commits that touched this file
git show <hash>              # what one commit changed
```

## Finding the commit that made a change

Say you want to know *when* a line got into a file. Two commands find it.

First, list only the commits that touched that file:

```bash
git log --oneline -- work/git-commits/journal.md
```

```
a1b2c3d journal: add day 3
9f8e7d6 journal: add day 2
4c5d6e7 journal: add day 1
```

The first column is each commit's short hash. The `--` means "what follows is a
file name, not an option".

Then look inside one commit with `git show` and its hash:

```bash
git show 9f8e7d6
```

It prints the commit's message, author and date, then its changes in the same
`+`/`-` style as `git diff`. If you see your line with a `+` in front of it, that
commit added it. (Press `q` to get back to the prompt if the output fills the
screen.)

On a long history, checking commits one by one gets slow. Two shortcuts:

```bash
git log -S "## Day 2" --oneline -- work/git-commits/journal.md   # only commits that added or removed that text
git blame work/git-commits/journal.md                            # each line, with the commit that last changed it
```

(GitHub and VS Code show the same "blame" view: look for **Blame** on a file's
page.)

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

Three more kinds of pattern, which you'll meet in real projects:

```
# A name ending in / ignores a whole folder and everything in it:
build/
# Ignore everything inside data/ ...
data/*
# ... except this one file. A line starting with ! is an exception:
!data/README.md
```

Why `data/*` and not `data/`? With `data/`, Git skips the whole folder and
never looks inside, so the `!data/README.md` exception does nothing. With
`data/*`, Git still sees the folder and can make the exception.

Not sure why a file is ignored, or why it isn't? Ask Git. `git check-ignore -v`
prints the file, the line number and the rule that matched:

```bash
git check-ignore -v data/big.csv
```

```
.gitignore:4:data/*	data/big.csv
```

(`4` is the line in the example file above; yours depends on your file.) If it
prints nothing, no rule matches that file.

Keep big files out of Git. GitHub warns you about a file over 50 MiB, and
refuses a push that has a file over 100 MiB (`remote: error: GH001: Large files
detected.`). Datasets and model files are often that big, so you ignore their
folders and keep them somewhere else. A big file that is already in a commit is
awkward to remove: see the last row of the table in
[Everyday undos](../git-undo/lesson.md#everyday-undos).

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

### A secret caught before the push

On many repos, GitHub scans every push for keys and tokens. If it finds one, it
refuses the push and says so (the `...` marks lines left out):

```
remote: error: GH013: Repository rule violations found for refs/heads/main.
...
remote: - Push cannot contain secrets
```

The message also has a link that lets you push the secret anyway. **Don't click
it.** Take the key out of your commits that aren't pushed yet, then push again.
[Everyday undos](../git-undo/lesson.md#a-secret-or-a-too-big-file-in-unpushed-commits)
shows how. If the key was ever public (in a pushed commit, a chat or a
screenshot), treat it as leaked: delete it and make a new one.

## Your project

You'll build one thing in this module: a **Git journal**, a small file where
you write what you learn, one commit per entry. You'll grow it in five tasks,
each building on the one before. Run the check after every task to get your ✓.

Start the module:

```bash
uv run course start git-commits
```

You'll get three files in `work/git-commits/`: `journal.md`, `scratch.tmp` and
`quiz.yaml`.

**Answer the quiz first.** Open `work/git-commits/quiz.yaml` and answer every
question. The checker only grades your project once the quiz passes, so do this
now. Then check:

```bash
uv run course check git-commits
```

### Task 1: Ignore temporary files

1. **See what Git sees.** Run:

   ```bash
   git status -u
   ```

   `-u` lists every untracked file one by one. (Plain `git status` shows a new
   folder as a single line, like `work/git-commits/`, and hides the files
   inside it.) You should see `journal.md`, `quiz.yaml` and `scratch.tmp`.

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

4. Check: `uv run course check git-commits`. Task 1 gets a ✓.

### Task 2: Commit your first journal entry

1. Open `work/git-commits/journal.md` and write your first entry at the end of
   it. An entry is a heading line (two `#` signs, a space and a title) and a
   sentence or two:

   ```markdown
   ## Day 1
   Today I learned what the staging area is for.
   ```

   Leave a blank line before the heading so the file is easy to read. Save.

2. Look at the change, stage it, look again, and commit:

   ```bash
   git diff                                  # your new lines, with a +
   git add work/git-commits/journal.md
   git diff --staged                         # what the commit will contain
   git commit -m "journal: add day 1"
   ```

   Entry commits' messages start with `journal: ` (lowercase, a colon, a
   space), and each one adds exactly **one** entry. `Journal: add day 1` (capital
   J) or `journal:add day 1` (no space) won't count. If that happens, don't fix
   the old commit: write the next entry and commit it with the right message.

3. Check: `uv run course check git-commits`.

### Task 3: Three entries, one commit each

Add two more entries, `## Day 2` and `## Day 3`, the same way as Task 2:
**write one entry, commit it, then write the next.** Each commit adds exactly
one entry:

```bash
git add work/git-commits/journal.md
git commit -m "journal: add day 2"
```

(and then the same for day 3, with `"journal: add day 3"`).

If one goes wrong, for example you put two entries in one commit, don't worry:
you don't need to fix it. Just add another entry in its own commit. The check
lists every journal commit with ✓ or ✗ and the reason, and needs three ✓.
Commits marked `·` aren't entries (like your Task 1 commit): that's fine too.

Run `git log --oneline` and admire your history. Then check:
`uv run course check git-commits`.

### Task 4: Choose what goes in a commit

Now make two unrelated changes at once, and commit them separately.

1. Write your fourth entry (`## Day 4`) at the end of `journal.md` and save.
   **Don't commit it yet.**

2. Add a comment line to your `work/git-commits/.gitignore`, on its own line
   above or below `*.tmp`, and save:

   ```
   # Scratch files from experiments
   ```

3. Stage **only** the `.gitignore`, and look:

   ```bash
   git add work/git-commits/.gitignore
   git status
   ```

   `git status` shows `.gitignore` under "Changes to be committed" and
   `journal.md` under "Changes not staged". (Don't use `git add -A` here: it
   would stage both.)

   Staged too much? If `journal.md` is under "Changes to be committed" too,
   unstage it (your edits stay in the file) and look again:

   ```bash
   git restore --staged work/git-commits/journal.md
   git status
   ```

4. Commit the `.gitignore` first, on its own, then the journal entry on its
   own. The order matters: the check looks for an entry commit **after** the
   `.gitignore`-only commit.

   ```bash
   git commit -m "git-commits: explain the ignore rule"
   git add work/git-commits/journal.md
   git commit -m "journal: add day 4"
   ```

This is what the staging area is for: one commit per idea. (Two ideas in the
**same** file? You can stage just one of them: see
[Staging only part of a file](#staging-only-part-of-a-file).) Check:
`uv run course check git-commits`.

**Committed both together by mistake?** That's fine: you don't need to undo it.
Make two new commits instead:

1. Add another comment line to `.gitignore` (for example
   `# Ignore editor leftovers`) and save.
2. Stage only that file with `git add work/git-commits/.gitignore`, check
   `git status`, and commit it.
3. Write one more entry (`## Day 5`) at the end of `journal.md`, save, then
   `git add work/git-commits/journal.md` and
   `git commit -m "journal: add day 5"`.

(If you committed Day 4 *before* the `.gitignore`, just do step 3.)

### Task 5: Find the commit that added an entry

*Optional.* The module is complete without it.

Play detective: which commit added your **second** entry (`## Day 2` if you
followed the examples)? Use what you learned in
[Finding the commit that made a change](#finding-the-commit-that-made-a-change):

1. List the commits that touched your journal:

   ```bash
   git log --oneline -- work/git-commits/journal.md
   ```

2. Run `git show <hash>` on the likely one. If you see `+## Day 2` among its
   added lines, you've found it. If not, try another.

3. Write that commit's hash (at least the 7 characters `git log --oneline`
   shows) into a new file, `work/git-commits/detective.txt`, and commit it.
   Replace `9f8e7d6` with your hash:

   ```bash
   echo 9f8e7d6 > work/git-commits/detective.txt
   git add work/git-commits/detective.txt
   git commit -m "git-commits: find the day 2 commit"
   ```

4. Check: `uv run course check git-commits`.

### Finish: commit and push

**Commit your quiz answers too, then push.** GitHub only sees what you commit
**and** push:

```bash
git add -A
git commit -m "git-commits: answer the quiz"
git push
```

If `git commit` says "nothing to commit", your answers went in with an earlier
commit already: just run `git push`.

## What you built

![A column of glass lanterns hangs up the glowing trunk, each holding the same tiny garden with one more flowerbed than the lantern below, each tied to the one beneath by a golden cord and wearing a blank ribbon, while an explorer at the foot reads up the column, the way your journal's history is a chain of whole-project snapshots, one entry per commit.](images/what-you-built.webp)

Your journal's history is that column of lanterns. Every entry went in as its
own commit, and so did your `.gitignore` rule. Each one holds the whole project
as it was at that moment, with a message saying what changed and a link to the
commit before it. `scratch.tmp` is in none of them. `git log --oneline` reads
the column from the top down, newest first, and `git show` opens any one
lantern.

**Something to think about:** an AI coding assistant changes twelve files for
you in one go: a bug fix, a renamed function, and a new feature that is only
half done. Would you record that as one commit or several, and how would you
decide where to cut? What would a teammate reading `git log` in six months
thank you for, and what would it cost you today?
