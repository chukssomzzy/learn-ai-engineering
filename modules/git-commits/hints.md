# Hints: Commits and history

## Task 1: Ignore temporary files

<details><summary>Hint 1</summary>

Use `git status -u` to see individual files: plain `git status` shows a new
folder as one line.
</details>

<details><summary>Hint 2</summary>

The pattern `*.tmp` matches every file ending in `.tmp`. Put it on a line of its
own in a file named exactly `.gitignore` (with the dot) inside
`work/git-commits/`. From the terminal:
`echo '*.tmp' > work/git-commits/.gitignore`. Then `git add -A` and commit.
</details>

<details><summary>Hint 3</summary>

If you committed `scratch.tmp` before adding the `.gitignore`, Git keeps tracking
it. Stop tracking it with `git rm --cached work/git-commits/scratch.tmp`, then
commit.
</details>

## Task 2: Commit your first journal entry

<details><summary>Hint 1</summary>

An entry starts with a heading line: two `#` signs, a space, and a title, e.g.
`## Day 1`. It has to be committed to count: saving the file isn't enough.
</details>

<details><summary>Hint 2</summary>

The commit message must start exactly `journal: ` (lowercase, colon, space).
`Journal: add day 1` (capital J) and `journal:add day 1` (no space) don't count:

```bash
git add work/git-commits/journal.md
git commit -m "journal: add day 1"
```

Don't try to fix an earlier commit. Write another entry and commit it with the
right message. The commit marked `·` (your Task 1 commit) isn't an entry, and
that's fine.
</details>

## Task 3: Three entries, one commit each

<details><summary>Hint 1</summary>

The check lists every commit that changed your journal, with ✓ or ✗ and the
reason (`·` means "not an entry", like your Task 1 commit). Commits marked ✗ or
`·` don't need fixing: just add more entries, each in its own commit with a
message starting exactly `journal: `.
</details>

<details><summary>Hint 2</summary>

"adds 2 entries, should add exactly 1" means you wrote two entries before
committing. Commit after **each** entry. To add one more: write it at the end of
`journal.md`, save, then `git add work/git-commits/journal.md` and
`git commit -m "journal: add day 5"`. Check again.
</details>

## Task 4: Choose what goes in a commit

<details><summary>Hint 1</summary>

The commit has to change **only** `work/git-commits/.gitignore`. Run
`git status` before committing: if `journal.md` is staged too, unstage it with
`git restore --staged work/git-commits/journal.md` (your edits stay).

Already committed both together (for example with `git add -A`)? That's fine;
don't undo it. Make two new commits:

1. Add another comment line to `.gitignore` and save. Stage only that file
   with `git add work/git-commits/.gitignore` and commit it on its own.
2. Your Day 4 entry is already committed, so write a **new** entry (`## Day 5`)
   at the end of `journal.md`, then `git add work/git-commits/journal.md` and
   `git commit -m "journal: add day 5"`.

The entry commit has to come **after** the `.gitignore`-only commit.
</details>

<details><summary>Hint 2</summary>

With both files edited and saved:

```bash
git add work/git-commits/.gitignore
git status            # .gitignore staged, journal.md not staged
git commit -m "git-commits: explain the ignore rule"
git add work/git-commits/journal.md
git commit -m "journal: add day 4"
```
</details>

## Task 5 (optional): Find the commit that added an entry

<details><summary>Hint 1</summary>

`git log --oneline -- work/git-commits/journal.md` lists only the commits that
changed your journal, newest first. Your second entry was probably added by
the commit just after your first one.
</details>

<details><summary>Hint 2</summary>

`git show <hash>` shows what a commit changed. The right one shows your second
entry's heading with a `+` in front. Put its hash, and nothing else before it,
in `work/git-commits/detective.txt`, then commit that file.
</details>
