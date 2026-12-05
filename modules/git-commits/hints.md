# Hints: Commits and history

## scratch.tmp is still showing up / was committed

<details><summary>Hint 1</summary>

Use `git status -u` to see individual files: plain `git status` shows a new
folder as one line.
</details>

<details><summary>Hint 2</summary>

The pattern `*.tmp` matches every file ending in `.tmp`. Put it in a file named
exactly `.gitignore` (with the dot) inside `work/git-commits/`.
</details>

<details><summary>Hint 3</summary>

If you committed `scratch.tmp` before adding the `.gitignore`, Git keeps tracking
it. Stop tracking it with `git rm --cached work/git-commits/scratch.tmp`, then
commit.
</details>

## "You need 3 commits whose message starts with journal: ..."

<details><summary>Hint 1</summary>

The check lists every commit that changed your journal, with ✓ or ✗ and the
reason. Commits marked ✗ don't need fixing: just add more entries, each in its
own commit with a message starting exactly `journal: ` (lowercase, colon, space).
</details>

<details><summary>Hint 2</summary>

To add one entry: write it at the end of `journal.md`, save, then
`git add work/git-commits/journal.md` and
`git commit -m "journal: add day 4"`. Check again.
</details>

## "Your journal has N entries"

<details><summary>Hint 1</summary>

An entry starts with a heading line: two `#` signs, a space, and a title, e.g.
`## Day 1`. It has to be committed to count.
</details>
