# Hints: Branches

## Task 1: Start a branch

<details><summary>Hint 1</summary>

Run `git status`. Its first line says which branch you're on. The about page
must be committed while you're on `add-about`, not on `main`. Create and
switch in one go with `git switch -c add-about`.
</details>

<details><summary>Hint 2</summary>

Saving the file isn't enough: commit it on the branch.

```bash
git switch -c add-about           # or `git switch add-about` if it already exists
git add work/git-branches/about.md
git commit -m "site: add the about page"
```

`git branch add-about` creates a branch but leaves you where you were. Use
`git switch -c` instead.
</details>

<details><summary>Hint 3</summary>

Committed about.md on `main` by mistake? Don't undo it. Make a new branch from
`main`, change the page there, and commit:

```bash
git switch main
git switch -c update-about
# add a line to work/git-branches/about.md and save
git add work/git-branches/about.md
git commit -m "site: update the about page"
```

In Task 2, merge `update-about` instead of `add-about`. In Task 3, delete it
along with the others: `git branch -d update-about`.
</details>

<details><summary>Taking a break, or `git push` failed?</summary>

On a new branch, `git push` fails with `has no upstream branch`. Pushing a
branch comes in the next module, so push `main` instead:

```bash
git status            # commit anything listed first
git switch main
git push
```

Your branch stays safe in your Codespace. When you come back,
`git switch add-about` (or whichever branch you were on).
</details>

## Task 2: Merge it back with a merge commit

<details><summary>Hint 1</summary>

A merge brings commits **into the branch you're on**. If you're still on
`add-about`, `git merge add-about` just says `Already up to date.` Switch first:
`git switch main`.
</details>

<details><summary>Hint 2</summary>

```bash
git switch main
git merge --no-ff --no-edit add-about
git log --oneline --graph --all    # a merge commit, where two lines join
```

`--no-ff` makes a merge commit even though a fast-forward was possible.
`--no-edit` keeps Git's message and skips the editor.
</details>

<details><summary>Hint 3</summary>

Git printed `Fast-forward`? Then `main` has no merge commit and the about page
looks as if you made it on `main`. Don't undo it. Make a new branch, change
the page, and merge that with `--no-ff`:

```bash
git switch -c update-about
# add a line to work/git-branches/about.md and save
git add work/git-branches/about.md
git commit -m "site: update the about page"
git switch main
git merge --no-ff --no-edit update-about
```
</details>

## Task 3: Two features in parallel

<details><summary>Hint 1</summary>

A new branch starts from the commit you're on. Run `git switch main` before
**each** `git switch -c`, so both branches start from `main`. Then commit only
that branch's page (`git add work/git-branches/links.md`, not
`git add work/git-branches`).

Already made `add-links` from `add-contact`? Don't undo it. Merge as usual,
then follow the check's message: it has you make `update-links` from `main`,
change the links page there, and merge that.
</details>

<details><summary>Hint 2</summary>

`git branch -d` said "not fully merged"? Then that branch isn't merged into
`main` yet, and Git won't delete unmerged work. Merge it first, then delete it:

```bash
git switch main
git merge --no-ff --no-edit add-contact
git branch -d add-contact
```
</details>

<details><summary>Hint 3</summary>

The whole task, start to finish:

```bash
git switch main
git switch -c add-contact
# create work/git-branches/contact.md and save
git add work/git-branches/contact.md
git commit -m "site: add the contact page"

git switch main
git switch -c add-links
# create work/git-branches/links.md and save
git add work/git-branches/links.md
git commit -m "site: add the links page"

git switch main
git merge --no-ff --no-edit add-contact
git merge --no-ff --no-edit add-links
git branch -d add-about add-contact add-links
```
</details>

## Task 4 (optional): Read the branch graph

<details><summary>Hint 1</summary>

In `git log --oneline --graph --all`, a merge commit is the `*` where two
lines join. Find the one whose message is `Merge branch 'add-contact'`.
</details>

<details><summary>Hint 2</summary>

Copy the 7 letters and digits just before `Merge branch 'add-contact'` (skip
the `*` and any `|` in front) into `work/git-branches/graph.txt`, then commit
the file while you're on `main`.
The commit `site: add the contact page` is the wrong one: that's the commit on
the branch, not the merge.
</details>
