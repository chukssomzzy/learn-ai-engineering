# Hints: Commits and history

## scratch.tmp is still showing up / was committed

<details><summary>Hint 1</summary>

The pattern `*.tmp` matches every file ending in `.tmp`. Put it in a file named
exactly `.gitignore` (with the dot) inside `work/git-commits/`.
</details>

<details><summary>Hint 2</summary>

If you committed `scratch.tmp` before adding the `.gitignore`, Git keeps tracking
it. Stop tracking it with `git rm --cached work/git-commits/scratch.tmp`, then
commit.
</details>

## "Only N commits start with journal:"

<details><summary>Hint 1</summary>

Check your messages with `git log --oneline -- work/git-commits/journal.md`.
Each entry commit must start with exactly `journal: ` (lowercase, colon, space).
</details>

<details><summary>Hint 2</summary>

Made a typo in your **last** commit's message? Fix it with
`git commit --amend -m "journal: add day 3"`. (Only do this before you push.)
Otherwise, just add more entries with correct messages: extra commits are fine.
</details>

## "A journal commit added more than one entry"

<details><summary>Hint 1</summary>

Each `journal:` commit should add exactly one `## ` heading. Write one entry,
commit it, then write the next. If one commit added two, add another entry
with its own commit, and make sure each later commit adds only one.
</details>
