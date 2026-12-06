# Hints: Pull requests on GitHub

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Push a branch

<details><summary>Hint 1</summary>

Run `git branch --show-current`. It should say `add-faq`. If it says `main`,
make the branch now with `git switch -c add-faq`: anything you've saved but not
committed comes along.
</details>

<details><summary>Hint 2</summary>

Saving `faq.md` isn't enough, and neither is committing it: the branch has to be
on GitHub. In order:

```bash
git add work/git-pull-requests/faq.md
git commit -m "faq: add the first question"
git push -u origin add-faq
```
</details>

<details><summary>Hint 3</summary>

`git push` says "The current branch add-faq has no upstream branch"? That's the
first push of a new branch: add `-u origin add-faq`, as above. After that, plain
`git push` works on this branch.
</details>

## Task 2: Open and merge your first PR

<details><summary>Hint 1</summary>

No **Compare & pull request** banner on your repo's page? It disappears after a
while. Open the **Pull requests** tab, click **New pull request**, set
`base: main` and `compare: add-faq`, then **Create pull request**.
</details>

<details><summary>Hint 2</summary>

Merged on GitHub, but the check still says it can't find the merge? Your
Codespace doesn't know yet. Run these two, in this order:

```bash
git switch main
git pull
```

`git pull` on `add-faq` doesn't update `main`.
</details>

<details><summary>Hint 3</summary>

The green button said **Squash and merge** or **Rebase and merge**? Squash
counts for this task. Rebase doesn't: the check can't see a pull request in the
history. Either way you don't need to undo anything: follow the steps in the
check's message to send one more small change through a pull request, and
choose **Create a merge commit** from the button's arrow.
</details>

<details><summary>Hint 4</summary>

`git pull` says "Need to specify how to reconcile divergent branches"? Your
`main` has a commit GitHub's doesn't, usually a `git merge` or a commit you
made on `main` without pushing. Run `git pull --rebase` (from Module 0) instead.
</details>

## Task 3: Update a PR before merging

<details><summary>Hint 1</summary>

The second commit goes on the **same branch** as the first, and you push it
with plain `git push`. Don't open a second pull request: the open one picks the
new commit up by itself. Its **Commits** tab should show 2 commits before you
merge.
</details>

<details><summary>Hint 2</summary>

Merged it with only 1 commit? You don't need to undo anything. Make one more
pull request with two commits:

```bash
git switch main
git pull
git switch -c add-glossary-2
# add a term to glossary.md, save
git add work/git-pull-requests/glossary.md
git commit -m "glossary: add merge commit"
git push -u origin add-glossary-2
# open the pull request on GitHub, then add another term, save
git add work/git-pull-requests/glossary.md
git commit -m "glossary: add remote"
git push
# merge it with "Create a merge commit", then:
git switch main
git pull
```
</details>

<details><summary>Hint 3</summary>

Use **Create a merge commit**, not **Squash and merge**: squashing folds the two
commits into one, so the history can't show the update.
</details>

## Task 4 (optional): Tidy up

<details><summary>Hint 1</summary>

`git branch -d` can't delete the branch you're on. Run `git switch main` first.
</details>

<details><summary>Hint 2</summary>

`git branch -a` still shows `remotes/origin/add-faq` after you deleted it on
GitHub? Your Codespace remembers it until you run `git fetch --prune`.
</details>

<details><summary>Hint 3</summary>

`git branch -d` says "not fully merged"? Your `main` doesn't have the merge
yet: run `git switch main`, then `git pull`, and try again.

Used **Squash and merge**? Squashing makes a new commit, so the branch's own
commits are never on `main`. While GitHub still has the branch (`origin/add-faq`
is in `git branch -a`), `-d` deletes it anyway, with a warning that it's "not
yet merged to HEAD". Once you've deleted it on GitHub and run
`git fetch --prune`, `-d` refuses. Either way, check on GitHub that the pull
request says **Merged**, then delete it with a capital D:
`git branch -D add-faq`.
</details>
