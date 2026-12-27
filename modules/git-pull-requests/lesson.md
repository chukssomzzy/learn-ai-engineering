# Pull requests on GitHub

In Module 2 you made branches and merged them with `git merge`, all inside your
Codespace. Nobody else saw the work until it was already on `main`. On a team
that's risky: a change goes in before anyone has looked at it.

This module moves the merge to GitHub. You'll push a branch, open a **pull
request**, look at the changes the way a reviewer does, update it, merge it on
GitHub, and bring the result back to your Codespace.

## What a pull request is

A **pull request** (a "PR") is a request on GitHub: *please merge my branch into
`main`*. It's a page on GitHub with:

- a **title** and a **description** saying what the change is and why,
- the list of **commits** on the branch,
- every line the branch changes (the **Files changed** tab),
- a place for **comments**, including comments on single lines,
- the results of automatic checks (like this course's **Course check**),
- a **Merge** button.

Nothing reaches `main` until someone presses that button. Until then you can keep
pushing commits to the branch, and the pull request updates itself.

![On a small wooden landing in a great lantern-hung tree that stands on an island, the copy of the project kept on GitHub, one explorer holds up a magnifying glass towards a side bough where a new lantern hangs apart from the trunk's own column of lanterns, while the explorer who brought it stands on the bough beside it, a blank sheet of paper with tags is tied to the bough, a clockwork bird looks on, and a coil of golden cord hangs on a hook at the top of the column, the way a pull request asks for a branch to be merged into main and lets it be read and discussed first.](images/a-look-before-it-joins.webp)

### Why teams use them

- **Review.** A teammate reads the change before it lands, and spots bugs and
  unclear code while they're still cheap to fix.
- **A record.** Months later, the pull request still explains *why* a change was
  made, with the whole discussion.
- **Checks.** Automatic tests run on the branch, so a broken change is caught
  before it reaches `main`.
- **`main` stays working.** Everyone builds on `main`, so it should always be in
  a good state. On many teams nobody pushes to `main` directly: every change
  goes through a pull request. ([How main is guarded at work](#how-main-is-guarded-at-work)
  shows how that's enforced.)

In this module your pull requests are in **your own repo**: you open them, you
review them, and you merge them. That's normal for solo projects too, and it's
exactly the same workflow you'll use on a team.

## Pushing a branch

A pull request compares two branches **on GitHub**, so your branch has to be
there first. A branch you made with `git switch -c` only exists in your
Codespace until you push it:

```bash
git switch -c add-faq                 # make a branch and switch to it (Module 2)
# ... edit, git add, git commit ...
git push -u origin add-faq            # send the branch to GitHub
```

- `origin` is the name Git gives the GitHub copy of your repo.
- `add-faq` is the branch to send.
- `-u` (short for `--set-upstream`) links your branch to the GitHub one, so next
  time a plain `git push` or `git pull` on this branch knows where to go. You
  only need `-u` the first time you push a branch.

The output ends with something like:

```
remote: Create a pull request for 'add-faq' on GitHub by visiting:
remote:      https://github.com/ada/learn-ai-engineering/pull/new/add-faq
 * [new branch]      add-faq -> add-faq
branch 'add-faq' set up to track 'origin/add-faq'.
```

That link opens a new pull request for your branch.

## Opening a pull request

Open your repo's page on GitHub. Just after a push, a yellow banner says
**add-faq had recent pushes** with a green **Compare & pull request** button.
Click it. (No banner? Open the **Pull requests** tab, click **New pull request**,
and choose your branch. Or use the link from the push output.)

At the top of the form, two drop-downs say which branches to compare:

```
base: main  ←  compare: add-faq
```

- **base** is the branch that will *receive* the changes: `main`.
- **compare** is the branch *with* the changes: yours.

The arrow points the way the changes go. Check that base says `main`.

Then fill in:

- **Title**: a short summary, like a commit message. `Add a FAQ`.
- **Description**: what changed and why, in a sentence or two. A reviewer reads
  this first. For bigger changes, say how you tested it.

Click **Create pull request**. Your PR gets a number, like `#1`, and its own page.

> You can also open one from the terminal with `gh pr create`. In this module,
> use the website so you see every part of it.

## Reading the Files changed tab

A pull request page has tabs: **Conversation**, **Commits**, **Checks** and
**Files changed**. **Files changed** shows every line the branch changes,
compared with `main`: added lines in green with a `+`, removed lines in red with
a `-`. It's the same idea as `git diff` from Module 1, but for the whole branch.

This is what a reviewer reads. Before you ask anyone to review, read it yourself:
it's the fastest way to catch a file you didn't mean to change.

## Reviews and comments

On the **Files changed** tab, hover over a line and click the blue **+** next to
it to comment on that exact line. Type your comment and click **Comment** (older
pages call it **Add single comment**): that posts it straight away. Don't pick
**Start a review**: that saves the comment as *Pending*, visible only to you,
until you click **Finish your review** (or **Review changes**) and then **Submit
review**. Clicked it by mistake? Those two clicks post your comment. Comments
on the **Conversation** tab are about the pull request as a whole.

On a team, a reviewer leaves comments, and then either **approves** the pull
request or **requests changes**. (GitHub doesn't let you approve your own pull
request, but you can comment on it.) You answer a comment by replying, or by
fixing the code.

Some pull requests are opened by AI coding agents, not by people. Review them
exactly like a teammate's: read every line in **Files changed**, and don't
approve code you can't explain.

## Updating a pull request

A pull request follows its **branch**, not a fixed set of commits. To change it,
commit on the same branch and push again:

```bash
# still on add-faq
git add work/git-pull-requests/faq.md
git commit -m "faq: answer the review comment"
git push
```

Refresh the pull request page: the new commit is in the **Commits** tab, and
**Files changed** shows the updated lines. You don't open a new pull request
and you don't close the old one. This is how you answer review comments.

(Plain `git push` works here because `-u` linked the branch the first time.)

This only works **while the pull request is open**. Once it's merged, it's
finished: commits you push to its branch afterwards don't join it, and they
don't reach `main`. New commits need a new branch (from an up-to-date `main`)
and a new pull request. So push every change you want in a pull request
*before* you click **Merge**.

## Merging on GitHub

When the pull request is ready, scroll to the bottom of the **Conversation** tab.
The green button has a small arrow next to it that offers three ways to merge:

- **Create a merge commit**: keeps every commit from the branch and adds a merge
  commit on `main`, just like `git merge --no-ff` in Module 2. **Use this one in
  this module.**
- **Squash and merge**: combines all the branch's commits into one new commit
  on `main`.
- **Rebase and merge**: copies each commit onto `main`, with no merge commit.

Many teams use **Squash and merge**, and some repos allow nothing else. Then
`main` gets exactly **one** commit for each pull request, which is easy to read
and easy to undo. Two things change:

- The pull request's **title** (and description) becomes that commit's message
  on `main`. So write the title like a good commit message: short, and about what
  changed.
- The branch's own commits never reach `main`. Only the new squashed commit
  does. Git can't tell that your branch's work is already there, so it calls the
  branch "not fully merged". Once the pull request says **Merged**, delete the
  local branch with `git branch -D` (capital D). See
  [Cleaning up branches](#cleaning-up-branches).

In this module, use **Create a merge commit**, because the check reads those
merge commits. Click **Merge pull request**, then **Confirm merge**. The pull
request turns purple: **Merged**.

The merge commit GitHub makes has a message like this:

```
Merge pull request #1 from ada/add-faq

Add a FAQ
```

The first line names the pull request and the branch; the second paragraph is
the pull request's title. That's how you (and the course checker) can tell from
`git log` alone that a change went through a pull request.

### Merging on GitHub vs merging in your Codespace

`git merge add-faq` in your Codespace (Module 2) and the green button on GitHub
both bring the branch into `main`. The difference is **where** and **who saw it**:

| | `git merge` in your Codespace | **Merge pull request** on GitHub |
|---|---|---|
| Where the merge happens | your Codespace's `main` | GitHub's `main` |
| Message | `Merge branch 'add-faq'`, or no merge commit at all if it fast-forwards | `Merge pull request #1 from ada/add-faq` |
| Reviewed first? | no | yes, on the pull request page |
| Next step | `git push` to send it to GitHub | `git pull` to bring it to your Codespace |

Remember the fast-forward from Module 2: if `main` hasn't moved since you made
the branch, `git merge add-faq` makes **no** merge commit. It just slides `main`
up to the branch's last commit, so after a `git push` nothing in the history
shows that a branch was ever merged, let alone reviewed. GitHub's **Create a
merge commit** always makes one.

From now on, when a branch is ready, merge it with a pull request, not with
`git merge`.

### How main is guarded at work

*Reading only: nothing to do here.* In your own repo you can push straight to
`main`. On a team you usually can't. `main` is **protected**: an admin sets
rules for it (GitHub calls them *rulesets*, or the older *branch protection
rules*), and GitHub enforces them for everyone. The usual rules:

- **Changes must come through a pull request.** A direct push to `main` is
  refused.
- **Approvals.** One or more teammates must approve the pull request first. A
  file called `CODEOWNERS` in the repo can say who must review which files, for
  example the team that owns the `billing/` folder.
- **Status checks.** Chosen checks, such as the tests, must pass on the branch.
- **Conversations resolved.** Every review comment must be marked resolved (each
  comment has a **Resolve conversation** button).

The merge box at the bottom of the **Conversation** tab lists what's still
missing, and the Merge button stays grey until it's all done:

- **Review required**: nobody has approved yet. Ask a teammate to review.
- **Changes requested**: a reviewer wants changes. Push fixes to the same
  branch, then ask them to look again.
- A check with a red ❌: open it, read why it failed, and fix the branch.
- A required check that says **Expected — Waiting for status to be reported**:
  the check never started for this pull request. Usually its workflow isn't set
  to run for pull requests like yours. Ask whoever owns the workflow.

If you forget, and push to a protected `main`, the push is refused. Depending on
how the repo is set up, you'll see one of these (the `...` marks lines left out):

```
remote: error: GH006: Protected branch update failed for refs/heads/main.
...
```

```
remote: error: GH013: Repository rule violations found for refs/heads/main.
...
remote: - Changes must be made through a pull request.
```

This is **not** the "someone pushed first" rejection from
[Module 5](../git-remotes/lesson.md#when-a-push-is-rejected). `git pull` and
pushing again won't help, because nobody may push to `main` at all. Nothing is
lost. Put your commits on a branch and open a pull request:

```bash
git switch -c fix-typo          # a new branch that carries your new commits
git push -u origin fix-typo     # then open a pull request for it
```

Your local `main` still has those commits too. After the pull request is merged,
run `git switch main` and `git pull`. (On a team that squash-merges, that
`git pull` may say your branches have diverged, because your `main` still holds
the old copies of your commits. If the pull request says **Merged**, make your
`main` match GitHub's with `git reset --hard origin/main`. It throws away any
commit on your `main` that isn't on GitHub, so run `git status` first and be
sure everything is in the merged pull request. [Module 8](../git-undo/lesson.md#git-reset---hard-moves-the-pointer)
explains `reset --hard`.)

## Bringing the merge home: git pull

The merge happened on GitHub, so your Codespace doesn't have it yet. Your local
`main` is now **behind** GitHub's `main`. Bring it up to date:

```bash
git switch main
git pull
```

`git pull` downloads the new commits from GitHub and moves your `main` forward
to match. Look at the result:

```bash
git log --oneline --graph -5
```

```
*   7c1d2e3 (HEAD -> main, origin/main) Merge pull request #1 from ada/add-faq
|\
| * 4b5a6c7 (origin/add-faq, add-faq) faq: add the first question
|/
* 2f3e4d5 git-pull-requests: start the module
```

The merge commit is the same shape as in Module 2, only GitHub made it.

Two things to remember:

- **Switch to `main` first.** `git pull` updates the branch you're on. If you
  run it on `add-faq`, it brings `add-faq` up to date and leaves your `main`
  behind.
- **Start every new branch from an up-to-date `main`.** Run
  `git switch main` and `git pull` before each `git switch -c`, so the new branch
  includes everything that's already been merged.

## Cleaning up branches

A merged branch has done its job. Its commits are on `main` now, so delete it in
both places.

**On GitHub.** Right after you merge, the pull request page shows a **Delete
branch** button. Click it. (Missed it? Open the closed pull request again: the
button is still at the bottom. Or use the **Branches** page, from the branch
drop-down on your repo's front page.)

**In your Codespace.** Delete the local branch. You can't delete the branch
you're on, so switch to `main`, and bring it up to date first so it has the
merge:

```bash
git switch main
git pull
git branch -d add-faq
```

```
Deleted branch add-faq (was 4b5a6c7).
```

`-d` is the safe delete: it refuses to delete a branch whose commits aren't
saved somewhere else, so you can't lose work by accident. Where it looks
depends on the branch:

- A branch you pushed with `-u`: Git looks at its **GitHub copy**,
  `origin/add-faq` (as your Codespace last saw it).
- A branch with no GitHub copy (never pushed, or deleted on GitHub and then
  pruned, see below): Git looks at the branch you're on.

So for a pushed branch, `-d` checks that your commits are **on GitHub**, not
that they're **merged**. Two messages you may meet:

- `warning: deleting branch 'add-faq' that has been merged to
  'refs/remotes/origin/add-faq', but not yet merged to HEAD`, followed by
  `Deleted branch add-faq`. The branch *is* deleted, but your `main` doesn't
  have its commits. Nothing is lost, the commits are still on GitHub. Check on
  GitHub that the pull request says **Merged**, then run `git pull` on `main`.
  (Not merged after all? `git switch add-faq` brings the branch back from
  GitHub.) On a team that squash-merges, you'll see this warning even after
  `git pull`: the squashed commit isn't the branch's own commits, so Git can't
  match them up. The pull request says **Merged**? Then ignore the warning.
- `error: the branch 'add-faq' is not fully merged`. Nothing was deleted: the
  branch has commits that aren't in the place Git checked (its GitHub copy, or
  your `main` if there's no GitHub copy any more).
  Run `git switch main` and `git pull`, then try again. Still refused? Look
  at the pull request on GitHub:
  - It says **Merged**, but it was merged with **Squash and merge** (or
    **Rebase and merge**). Its commits on `main` are new copies, so Git can't
    tell your branch's work is there. The work **is** safe on `main`: check
    `git log --oneline main`. Delete the branch with a capital D:
    `git branch -D add-faq`. (`-D` skips the safety check, so use it only
    after the pull request says **Merged**.)
  - It isn't merged, or there's no pull request. The branch has commits you
    never pushed (or never merged). Push them and merge them through a pull
    request first.

**Your Codespace's memory of GitHub's branches.** `git branch -a` lists your
branches **and** `remotes/origin/...` entries. Those are *remote-tracking
branches*: where each branch was on GitHub the last time your Codespace talked
to it. Deleting a branch on GitHub doesn't remove them. This does:

```bash
git fetch --prune
```

`git fetch` asks GitHub for its latest state without changing your branches;
`--prune` removes the `origin/...` entries for branches that no longer exist
there.

You'll probably also see `remotes/origin/HEAD -> origin/main`. That isn't a
branch: it only records which branch is GitHub's default. Leave it.

The whole tidy-up, once the pull request is merged and you've clicked **Delete
branch** on GitHub:

```bash
git switch main
git pull
git branch -d add-faq
git fetch --prune
```

## Your project

You'll build **Your first PRs**: a small FAQ and a glossary for this course,
each added to `main` through a pull request. You'll do it in four tasks. Task 4
is optional. Run the check after every task.

Start the module, on `main`:

```bash
git switch main
uv run course start git-pull-requests
```

You'll get `work/git-pull-requests/README.md` and `quiz.yaml`.

**Answer the quiz first.** Open `work/git-pull-requests/quiz.yaml`, answer every
question, save, and check:

```bash
uv run course check git-pull-requests
```

Once the quiz passes, commit the starter files and your answers on `main`, and
push:

```bash
git add work/git-pull-requests
git commit -m "git-pull-requests: start the module"
git push
```

This is the last commit you'll push straight to `main` in this module. From
Task 1 on, every change goes through a pull request.

### Task 1: Push a branch

1. Make a branch for your change, starting from `main`:

   ```bash
   git switch -c add-faq
   ```

2. Create `work/git-pull-requests/faq.md` with a heading and your first question
   and answer, and save it:

   ```markdown
   # FAQ

   ## What is a pull request?
   A request to merge one branch into another, on a page where the change can be
   reviewed first.
   ```

   Write the answer in your own words if you like.

3. Commit it on your branch:

   ```bash
   git add work/git-pull-requests/faq.md
   git commit -m "faq: add the first question"
   ```

4. Push the branch to GitHub:

   ```bash
   git push -u origin add-faq
   ```

5. Check: `uv run course check git-pull-requests`. Task 1 gets a ✓.

### Task 2: Open and merge your first PR

1. **Open the pull request.** On your repo's page, click **Compare & pull
   request** (or follow the link from the push output). Check it says
   `base: main ← compare: add-faq`. Give it the title `Add a FAQ` and a
   one-sentence description, then click **Create pull request**.

2. **Read it like a reviewer.** Open the **Files changed** tab and read your
   lines. Leave a comment on one of them (the blue **+** next to the line, then
   **Comment**, not *Start a review*).

   The **Course check** runs on your branch too, and shows a ❌ on the pull
   request until the whole module is done. That's expected here, and it doesn't
   block the merge. On a real project a red ❌ means *stop*: open the check,
   read why it failed, and fix the branch first. Many repos even grey out the
   Merge button until every required check passes (see
   [How main is guarded at work](#how-main-is-guarded-at-work)).

3. **Merge it.** Back on the **Conversation** tab, make sure the green button
   says **Merge pull request** (if it says *Squash and merge* or *Rebase and
   merge*, click its arrow and choose **Create a merge commit**). Click it, then
   **Confirm merge**.

   GitHub then offers a **Delete branch** button. Click it now or leave it for
   Task 4: either is fine.

4. **Bring the merge to your Codespace:**

   ```bash
   git switch main
   git pull
   git log --oneline --graph -5
   ```

   You should see `Merge pull request #1 from <you>/add-faq` at the top (your
   number may differ).

5. Check: `uv run course check git-pull-requests`.

If the check says `faq.md` reached `main` without a pull request (for example,
you merged with `git merge` in your Codespace), you don't need to undo anything:
the message tells you how to send one more small change through a pull request.

### Task 3: Update a PR before merging

This time you'll change the pull request after opening it, the way you would to
answer a reviewer.

1. Start from an up-to-date `main` and make a new branch:

   ```bash
   git switch main
   git pull
   git switch -c add-glossary
   ```

2. Create `work/git-pull-requests/glossary.md` with one term, commit it and push
   the branch:

   ```markdown
   # Glossary

   - **branch**: a separate line of commits, so work can happen side by side.
   ```

   ```bash
   git add work/git-pull-requests/glossary.md
   git commit -m "glossary: add branch"
   git push -u origin add-glossary
   ```

3. Open a pull request for `add-glossary` (title `Add a glossary`), the same way
   as in Task 2. **Don't merge it yet.**

4. Pretend a reviewer commented: "Please add *pull request* too." Add a second
   term to `glossary.md`, then commit and push to the **same branch**:

   ```markdown
   - **pull request**: a request to merge one branch into another, with a page
     for review.
   ```

   ```bash
   git add work/git-pull-requests/glossary.md
   git commit -m "glossary: add pull request"
   git push
   ```

   Refresh the pull request: the **Commits** tab now shows 2 commits.

5. Merge it with **Create a merge commit**, then bring it home:

   ```bash
   git switch main
   git pull
   ```

6. Check: `uv run course check git-pull-requests`.

### Task 4: Tidy up

*Optional.* The module is complete without it.

Your branches `add-faq` and `add-glossary` are merged, so delete them everywhere
(see [Cleaning up branches](#cleaning-up-branches)):

1. **On GitHub:** open each merged pull request and click **Delete branch**.
2. **In your Codespace:**

   ```bash
   git switch main
   git pull
   git branch -d add-faq add-glossary
   git fetch --prune
   git branch -a
   ```

   `git branch -a` should list `main` and `remotes/origin/main`, with no
   `add-faq` or `add-glossary` left. You'll probably also see
   `remotes/origin/HEAD -> origin/main` (it only records GitHub's default
   branch) and maybe `remotes/origin/progress` (the course's progress card).
   Keep both.

3. Check: `uv run course check git-pull-requests`.

If you made extra branches to fix a mistake, and merged them through pull
requests, delete those too: the check lists any it still finds.

### Finish

Your work is already on GitHub: every pull request you merged put it on `main`.
Run `git status`. If it lists changes (for example, you edited your quiz
answers), commit them and push. Quiz answers are course bookkeeping, not part
of the project, so this is the one exception to "everything through a pull
request": pushing them straight to `main` is fine.

```bash
git add work/git-pull-requests
git commit -m "git-pull-requests: update the quiz"
git push
```

Then open the **Actions** tab and watch your check on `main` go green.

## What you built

![Later on the same island tree, two boughs curl out from the glowing trunk, the lower carrying one lantern and the upper two, and where each bough meets the trunk hangs one more lantern with a blank sheet of paper and tags tied to it, while the landing stands empty with the magnifying glass on its peg and an explorer rows home with a glowing lantern in the bow, the way your FAQ and glossary each reached main through a pull request that stays on GitHub as a record.](images/what-you-built.webp)

The tree on the island is your repo on GitHub, and its trunk is GitHub's
`main`. Your FAQ and your glossary each went out on a bough of their own, and
neither joined the trunk when you pushed it. Each waited there with its pull
request open until you pressed the button, and the glossary's bough gained a
second commit while it waited. The landing is the pull request's page, and the
magnifying glass is its **Files changed** tab, where a change is read before
it joins. The lantern where each bough comes back in is the commit GitHub made
when you merged, and the paper tied to it is the pull request: its title, its
description and its comments, kept on GitHub for anyone who asks later why the
change was made. The boat is `git pull`, carrying a copy of that commit home
to the `main` in your Codespace. If you did Task 4, the branch names are gone
and nothing else is: the commits and the pull requests are all still there.

**Something to think about:** in this module you opened each pull request,
reviewed it and merged it yourself. What can you catch by reading your own
change on that page, and what will only ever be caught by someone who didn't
write it? On a team where everyone is busy and approving takes one click, what
would make a review more than a formality?
