# Rewriting history: rebase

Real branches are messy. You commit "wip" before lunch, "fix typo" five
minutes later, and "oops" when you spot what you forgot. Meanwhile `main` moves
on without you. Before you open a pull request, you can tidy all of that up so
your branch tells a clean story, sitting neatly on top of the latest `main`.

The tool for that is **rebase**. This module shows what it does, when it's the
right tool (and when it's dangerous), and how to get out of trouble when a
rebase goes wrong.

## What rebase does

You made a branch `soup` from `main` a while ago. Since then, `main` got new
commits too:

```
main:  A ── B ── C
             \
soup:         X ── Y
```

`git rebase main`, run while you're on `soup`, moves your work to the end of
`main`:

```bash
git switch soup
git rebase main
```

```
main:  A ── B ── C
                  \
soup:              X' ── Y'
```

Step by step, Git:

1. finds the commits on `soup` that `main` doesn't have (`X` and `Y`),
2. sets them aside and moves `soup` to `main`'s newest commit (`C`),
3. **replays** your commits on top, one at a time, as new commits `X'` and `Y'`.

`X'` has the same changes and the same message as `X`, but a **new hash**. A
commit's hash is worked out from everything in it, including its parent. `X`'s
parent was `B`; `X'`'s parent is `C`. Different parent, different commit. That's
why rebasing is called **rewriting history**: your branch now holds new
commits that replace the old ones.

The old `X` and `Y` aren't deleted straight away. Nothing points at them any
more, but the reflog remembers them (you met it in the undo module), which is
how you can undo a rebase. See [Undoing a botched rebase](#undoing-a-botched-rebase).

![Three lanterns climb a glowing trunk while two dim but whole lanterns still hang on an old bough off the middle one, and an explorer on a ladder hangs bright copies of them above the top lantern, one by one in the same order, their same flowerbeds now beside the newest garden's roses, the way a rebase replays your commits as new commits on top of main and leaves the originals behind.](images/replayed-on-top.webp)

You've rebased before without the name: `git pull --rebase` in the remotes
module fetches your teammates' commits and then replays yours on top of them.

## Rebase or merge?

Both bring `main`'s new work into your branch. The difference is what history
looks like afterwards.

```
git merge main (on soup):              git rebase main (on soup):

A ── B ── C                            A ── B ── C ── X' ── Y'
      \    \
       X ── Y ── M     (M: a merge commit)
```

- **Merge** keeps history exactly as it happened and adds a merge commit that
  joins the two lines. It never changes existing commits, so it's always safe,
  even on branches other people use.
- **Rebase** gives a straight line, as if you'd started your work today. It's
  easier to read, but it replaces your commits with new ones, so it's only safe
  for commits nobody else has (see the next section).

| Situation | Use |
|---|---|
| Bring the latest `main` into **your own** branch before you share it or open a PR | Rebase (merging works too; many teams prefer the straight line) |
| Tidy your own messy commits before anyone sees them | Interactive rebase (below) |
| Finish a feature: bring a branch **into** `main` | Merge (`git merge --no-ff`, or GitHub's **Merge pull request** button) |
| A branch other people also commit to or pull from | Merge. Never rebase it |

## The golden rule

**Never rebase commits that other people already have.**

Rebasing replaces commits with new ones. If you've pushed `soup` and a
teammate has pulled it, their copy still has the old `X` and `Y`. Your rebased
branch has `X'` and `Y'`: the same work under different hashes. Git sees two
unrelated sets of commits, and the next pull mixes them up, with the same
changes twice and conflicts with yourself.

Worse, a normal push of a rebased branch is **rejected**, because it doesn't
just add commits on top (you saw why in the remotes module). The only way to
push it is to force it, and forcing a shared branch throws away whatever your
teammates pushed to it.

So:

- **Safe:** commits only on your computer (not pushed yet). Rebase freely.
- **Safe, with care:** a branch you pushed for your own pull request, that
  nobody else commits to. After rebasing it, push with `--force-with-lease`
  (below).
- **Never:** `main`, or any branch other people commit to or pull from.

### Pushing a rebased branch: --force-with-lease

Say you'd pushed `soup` for a pull request, then rebased it on the latest
`main`. `git push` is rejected. Push it with:

```bash
git push --force-with-lease
```

Plain `--force` makes the branch on GitHub point at your commits, whatever was
there. `--force-with-lease` is the careful version: it only overwrites the
branch if it's still where you last saw it. If someone pushed to it since you
last fetched or pulled, it refuses, and nothing is lost. Use it on your own
branches only. Never force-push `main`.

## Rebasing a branch onto main

The everyday rebase is the one you saw above. Two things to remember:

- **A rebase moves the branch you're on.** You name the branch to build on.
  To move `soup` on top of `main`, be on `soup` and run `git rebase main`.
  (On `main`, `git rebase main` just says `Current branch main is up to date.`)
- **Commit everything first.** A rebase refuses to start with uncommitted
  changes (`error: cannot rebase: You have unstaged changes.`).

```bash
git switch soup
git rebase main
```

Git prints `Successfully rebased and updated refs/heads/soup.` Two commands
help you see the result:

```bash
git log --oneline --graph --all   # every branch, drawn as a graph
git log --oneline main..soup      # only the commits on soup that main doesn't have
```

**Rebasing onto GitHub's main.** In a real project, your teammates push to
`main` on GitHub, and your local `main` only learns about it when you fetch.
`git rebase main` builds on your local `main`, which may be behind. To build
on the latest work, fetch first, then rebase onto the remote's copy:

```bash
git fetch                  # download new commits; moves origin/main, not main
git rebase origin/main     # put your branch on top of GitHub's main
```

(Or bring `main` up to date first, with `git switch main` and `git pull`, then
`git switch soup` and `git rebase main`.) `git pull --rebase`, from the
remotes module, does the fetch and the rebase in one step, onto the branch
you're tracking. The practice repo has no remote, so here you'll rebase onto
the local `main`.

## When a rebase hits a conflict

A rebase replays your commits one at a time. If one of them changed the same
lines as a commit on `main`, Git can't replay it on its own. It stops at that
commit:

```
CONFLICT (content): Merge conflict in menu.md
error: could not apply 1c5f3b0... Put the soup on the menu
hint: Resolve all conflicts manually, mark them as resolved with
hint: "git add/rm <conflicted_files>", then run "git rebase --continue".
```

`git status` says `interactive rebase in progress` (yes, even for a plain
`git rebase`: Git uses the same machinery) and lists the file under
"Unmerged paths". The commits before this one are already replayed; the rest
are waiting.

To carry on:

1. Open the file and make it say what you want, as in the conflicts module.
   Delete the three marker lines.
2. `git add <file>` tells Git the conflict is solved.
3. `git rebase --continue` (not `git commit`) commits it and replays the rest.
   Git opens your editor with the commit's message: keep it, save and close
   (see [Choosing an editor](#choosing-an-editor)).

If a later commit conflicts too, Git stops again: same steps. When it prints
`Successfully rebased`, you're done.

**Backing out:** `git rebase --abort` puts everything back as it was before
the rebase started. It only works while the rebase is stopped.

**Don't skip.** Git also suggests `git rebase --skip`. That throws the
conflicting commit away, and with it your work. You almost never want it.

### Ours and theirs are swapped

You met this in the conflicts and remotes modules, and it matters most here.
A rebase starts from `main` and replays *your* commits on top, so the sides are
the other way round from a merge:

```
<<<<<<< HEAD
- Cheese toastie: 4.20
=======
- Cheese toastie: 4.00
- Tomato soup: 3.50
>>>>>>> 1c5f3b0 (Put the soup on the menu)
```

| | During a rebase | During a merge |
|---|---|---|
| Between `<<<<<<< HEAD` and `=======` | **main's** version (what you're rebasing onto) | Your branch |
| Between `=======` and `>>>>>>>` | **Your** commit (the `>>>>>>>` line names it) | The other branch |
| VS Code **Accept Current Change** keeps | main's | Yours |
| VS Code **Accept Incoming Change** keeps | **Yours** | Theirs |

Here, main's side has Ada's new toastie price, and your commit has the old
price plus your new soup line. Neither side is right on its own: you want
Ada's toastie line **and** your soup line. Read the lines, not the labels.

## Interactive rebase: rewrite your branch

`git rebase -i main` (`-i` for interactive) replays your commits onto `main`
like before, but first it shows you the list of commits and lets you change
what happens to each one: squash some together, rename them, reorder them, or
drop them. If your branch is already on top of `main`, the commits stay where
they are and only the changes you ask for happen.

### Choosing an editor

An interactive rebase opens a file in a text editor and **waits until you
close it**. To see which editor Git will use:

```bash
git var GIT_EDITOR
```

**In Codespaces (or VS Code on your computer)**, tell Git to use VS Code. Run
this inside the practice repo, and it applies to that repo only:

```bash
git config core.editor "code --wait"
```

Run `git var GIT_EDITOR` again: it should now say `code --wait`. `--wait`
makes Git wait until you close the tab. Then, every time Git opens a file:
edit it, save (Ctrl+S, or Cmd+S on a Mac), and **close the tab** (Ctrl+W or
Cmd+W). Until you do, the terminal says
`hint: Waiting for your editor to close the file...` and seems stuck.

**In a plain terminal** (`code: command not found`), Git uses a terminal
editor, often Vim (a screen with `~` down the left side). Press `i` to start
typing, use the arrow keys to move, then press `Esc`, type `:wq` and press
Enter to save and close. In nano, save with Ctrl+O then Enter, and close with
Ctrl+X.

(For the curious: Git reads the editor for the todo list from
`GIT_SEQUENCE_EDITOR`, and for messages from `GIT_EDITOR`. Pointing them at a
script lets a program edit the list instead of you. That's how this course's
own tests run a rebase.)

### The todo list

`git rebase -i main` opens a file like this (your hashes will differ):

```
pick 1a2b3c4 Add a tomato soup recipe
pick 5d6e7f8 wip
pick 9a0b1c2 menu

# Rebase 2d7a48f..9a0b1c2 onto 2d7a48f (3 commands)
#
# Commands:
# p, pick <commit> = use commit
# r, reword <commit> = use commit, but edit the commit message
# ...
```

(Newer Git puts a `#` before each message: `pick 1a2b3c4 # Add a tomato soup
recipe`. It works the same.)

This is the **todo list**: the plan for the rebase, one commit per line.

- **Oldest first.** The top line is replayed first. That's the opposite of
  `git log`, which shows the newest first.
- Lines starting with `#` are help text. Git ignores them.
- To change the plan, change the word at the start of a line, or move lines
  around. Then save and close: Git carries out the plan from top to bottom.
- Closing it without changes replays the commits as they are.

| Word | Short | What happens to that commit |
|---|---|---|
| `pick` | `p` | Kept as it is |
| `reword` | `r` | Kept, but Git opens its message for you to change |
| `squash` | `s` | Melded into the commit **above** it; Git opens both messages so you can combine them |
| `fixup` | `f` | Melded into the commit **above** it; its own message is thrown away |
| `drop` | `d` | Removed (deleting the line does the same) |

### Squash and fixup

Small "fix typo" or "oops" commits clutter history: whoever reads it later
wants one commit that adds the recipe, correctly, not a recipe and then a
repair. Melding the repair into the commit it repairs is called
**squashing**.

`squash` and `fixup` both meld a commit into the one **just above it** in the
list. So first move the fix-up's line to just below the commit it fixes, then
change its word:

```
pick 1a2b3c4 Add a tomato soup recipe
fixup 3d4e5f6 fix typo
pick 5d6e7f8 wip
```

Now "fix typo" becomes part of "Add a tomato soup recipe", and the result is
one commit with that message. Use `fixup` when the fix-up's message is
worthless ("oops"); use `squash` when you want to combine the two messages into
a new one (Git opens the editor with both).

In VS Code, **Alt+Up** / **Alt+Down** (Option on a Mac) moves the line the
cursor is on. Or cut the line (Ctrl+X with nothing selected cuts the whole
line) and paste it where it belongs.

A fix-up left in place (without moving its line) is melded into whatever
commit is above it, which is usually the wrong one.

### Reword

Change `pick` to `reword` (or `r`) on a commit's line, save and close. When
the rebase reaches that commit, Git opens its message in the editor. Change
the first line, save and close, and the rebase carries on. With two `reword`
lines, the editor opens twice, one message at a time.

A good message says what the commit does, starting with a verb: "Add the
cooking steps", not "wip". `git log --oneline` shows only that first line, so
make it count.

(To change only your **newest** commit's message, `git commit --amend` is
quicker, as in the undo module.)

### Reorder and drop

Move lines up or down to change the order commits are replayed in. Change a
line's word to `drop` (or delete the line) to remove that commit from the
branch.

Careful with both:

- A commit that changes lines a later commit also changes may conflict when
  you swap them. Solve it like any rebase conflict.
- A dropped commit is gone from the branch, with its work. If you still want
  that work somewhere, copy it to another branch with `git cherry-pick`
  **before** you drop it. (If you forget, the reflog still has it.)

### Bonus: git commit --fixup and --autosquash

If you know a commit is a fix-up when you make it, let Git do the moving:

```bash
git commit -a --fixup 1a2b3c4     # the hash of the commit this one fixes
```

That commit is called `fixup! Add a tomato soup recipe`. Later,

```bash
git rebase -i --autosquash main
```

opens the todo list with every `fixup!` commit already moved under its target
and marked `fixup`. Save and close, and they're squashed.

## Undoing a botched rebase

Lost a commit? Squashed the wrong thing? A rebase doesn't delete the old
commits, so you can always go back.

**While the rebase is stopped** (at a conflict): `git rebase --abort` puts your
branch back exactly as it was before the rebase.

**Just after a rebase finished:** Git saves where your branch was before the
rebase as `ORIG_HEAD`. Go back to it:

```bash
git reset --hard ORIG_HEAD
```

**Later:** other commands (reset, merge, another rebase) also change
`ORIG_HEAD`. Then ask the branch's reflog where it has been:

```bash
git reflog soup
```

```
547f520 soup@{0}: rebase (finish): refs/heads/soup onto 2d7a48fb5c8a...
e6e2aac soup@{1}: commit: fix typo
68560a1 soup@{2}: commit: Add the wifi details
```

Newest first. `soup@{0}` is where `soup` is now; `soup@{1}` is where it was
before its last move (here: before the rebase). Pick the line from before your
mistake and reset to it, by its name or its hash:

```bash
git reset --hard soup@{1}
```

Then redo the rebase, more carefully. `git reset --hard` also throws away
uncommitted changes in your files, so run `git status` first and commit
anything you want to keep.

## Handing in your work: git bundle

The checker can't see your practice repo: it isn't part of your course repo.
So, as in the earlier Git modules, you hand it in as a **bundle**, one file you
can commit. Make it with `--all`, which packs every branch (`main`, `soup` and
any you make):

```bash
git bundle create ../../work/git-rebase/answer.bundle --all
```

A bundle is a snapshot: if you change the practice repo afterwards, make the
bundle again. And finish (or abort) any rebase first: a branch only moves when
its rebase finishes.

## Moving between the two repos

This project happens in a second repository inside your course folder, so
you'll move between folders:

| Command | What it does |
|---|---|
| `pwd` | Prints the folder you're in |
| `cd .scenarios/git-rebase` | Moves into the practice repo (from the course folder) |
| `cd ../..` | Moves up two folders: back to the course folder |
| `cat <file>` | Prints a file, e.g. `cat menu.md` |

Git commands act on the repository of the folder you're in. `uv run course ...`
commands only work from the course folder.

## Your project

You work at the Corner Cafe. On Friday afternoon you started a `soup` branch
to add a tomato soup to the menu, and committed in a hurry. Your branch has
everything this module is about:

```
fix typo                    fixes the typo in the recipe's title
Add the wifi details        nothing to do with soup: it belongs in its own change
oops                        adds the price you forgot in "menu"
menu                        puts the soup on the menu
wip                         adds the cooking steps
Add a tomato soup recipe
```

Meanwhile the team kept working on `main`, and Ada has a price update waiting
on her `prices` branch. Nobody else has your `soup` branch yet, so you're free
to rewrite it. You'll tidy it in four tasks, plus an optional fifth.

Start the module from the course folder:

```bash
uv run course start git-rebase
```

This creates your files in `work/git-rebase/` and the practice repo in
`.scenarios/git-rebase/`.

**Answer the quiz first**, in `work/git-rebase/quiz.yaml`, then run
`uv run course check git-rebase`. The tasks are only checked once the quiz
passes. Wrong answers come with a link to the section to re-read.

Messed up the practice repo? From the course folder, run
`uv run course start git-rebase --reset-scenario` for a fresh one. Your work
there is gone after a reset (your files in `work/git-rebase/` are kept), so
redo the tasks and make the bundle again.

### Task 1: Put your branch on top of main

1. Go into the practice repo and look around:

   ```bash
   cd .scenarios/git-rebase
   git log --oneline --graph --all
   ```

   You'll see this (the same hashes for everyone, for now):

   ```
   * 129b7d8 Update the prices
   * 2d7a48f Add a contact page
   * d9f6598 Add the opening hours
   | * e6e2aac fix typo
   | * 68560a1 Add the wifi details
   | * a87031e oops
   | * be56fbf menu
   | * 4e91dfc wip
   | * 703a3cd Add a tomato soup recipe
   |/
   * 58cc601 Start the cafe menu
   ```

   Your six commits branch off "Start the cafe menu". `main` has two newer
   commits, and Ada's `prices` branch one more on top of those.
   (`git branch` shows which branch is which; the `*` marks yours.)

2. Rebase `soup` onto `main`:

   ```bash
   git switch soup
   git rebase main
   ```

   `main` only added new files (`hours.md` and `contact.md`), so there's no
   conflict. Git prints `Successfully rebased and updated refs/heads/soup.`

3. Look again:

   ```bash
   git log --oneline --graph --all
   ```

   Your six commits now come after "Add a contact page", in a straight line,
   with new hashes. `ls` shows `hours.md` and `contact.md` on your branch.

4. Hand in your work as a bundle, then go back to the course folder and check:

   ```bash
   git bundle create ../../work/git-rebase/answer.bundle --all
   cd ../..
   uv run course check git-rebase
   ```

   Task 1 should get a ✓. Make the bundle again after every task.

### Task 2: Squash the fix-up commits

"fix typo" repairs the recipe commit, and "oops" repairs "menu". Meld each into
the commit it repairs.

1. Go back into the practice repo and set up your editor (see
   [Choosing an editor](#choosing-an-editor)). In Codespaces:

   ```bash
   cd .scenarios/git-rebase
   git config core.editor "code --wait"
   ```

   (A fresh practice repo from `--reset-scenario` doesn't have this setting:
   run it again after a reset.)

2. Start an interactive rebase:

   ```bash
   git rebase -i main
   ```

   The todo list opens (your hashes differ):

   ```
   pick c45ebdf Add a tomato soup recipe
   pick b8bc844 wip
   pick 3441a46 menu
   pick 7ac8951 oops
   pick 1661e94 Add the wifi details
   pick 547f520 fix typo
   ```

3. Edit it:
   - "oops" is already right below "menu": change its `pick` to `fixup`.
   - Move the "fix typo" line up to just below "Add a tomato soup recipe",
     and change its `pick` to `fixup`.

   It should read:

   ```
   pick c45ebdf Add a tomato soup recipe
   fixup 547f520 fix typo
   pick b8bc844 wip
   pick 3441a46 menu
   fixup 7ac8951 oops
   pick 1661e94 Add the wifi details
   ```

   Save and close the file. Git prints `Successfully rebased`.

4. Check the result:

   ```bash
   git log --oneline main..soup
   git show HEAD~3
   ```

   Four commits are left. `HEAD~3` means "three commits before the newest":
   the recipe commit. Its changes now add `+# Tomato soup`, spelled right from
   the start. (If the output fills the screen, press `q` to get back.)

5. Make the bundle again and check:

   ```bash
   git bundle create ../../work/git-rebase/answer.bundle --all
   cd ../..
   uv run course check git-rebase
   ```

### Task 3: Reword unclear messages

The team's rule: a commit message says what the commit does, starting with a
verb. Two of yours don't. Rename them to exactly:

| Now | Should be |
|---|---|
| `wip` | `Add the cooking steps` |
| `menu` | `Put the soup on the menu` |

1. In the practice repo, start an interactive rebase:

   ```bash
   cd .scenarios/git-rebase
   git rebase -i main
   ```

2. Change `pick` to `reword` on the `wip` and `menu` lines (leave the others
   as `pick`). Save and close.

3. Git opens the editor with the message `wip`. Replace that line with
   `Add the cooking steps`, save and close. Then it opens `menu`: replace it
   with `Put the soup on the menu`, save and close.

   After each message Git prints a line like
   `[detached HEAD 4d5e6f7] Add the cooking steps`. That's normal: while a
   rebase runs, Git builds the new commits without being on any branch
   ("detached HEAD"), and moves `soup` to them when it's done.

4. Check, and hand it in:

   ```bash
   git log --oneline main..soup
   git bundle create ../../work/git-rebase/answer.bundle --all
   cd ../..
   uv run course check git-rebase
   ```

   The log reads, newest first: "Add the wifi details", "Put the soup on the
   menu", "Add the cooking steps", "Add a tomato soup recipe".

### Task 4: Rebase through a conflict

Ada's price update has been approved. In the practice repo you play both
parts: merge her branch into `main` (as GitHub's **Merge pull request** button
would), then bring `soup` up to date. This time there's a conflict.

1. Merge Ada's branch into `main`:

   ```bash
   cd .scenarios/git-rebase
   git switch main
   git merge --no-ff --no-edit prices
   ```

2. Go back to `soup` and rebase it onto the new `main`:

   ```bash
   git switch soup
   git rebase main
   ```

   Git stops: `CONFLICT (content): Merge conflict in menu.md`. Ada changed the
   toastie's price, right above the line where you added the soup.

3. Practise backing out once:

   ```bash
   git status
   git rebase --abort
   git status
   git log --oneline -3   # only the newest 3 commits
   ```

   You're back on `soup` exactly as before. Now start again for real:

   ```bash
   git rebase main
   ```

4. Look at the conflict (`cat menu.md`):

   ```
   ## Food

   <<<<<<< HEAD
   - Cheese toastie: 4.20
   =======
   - Cheese toastie: 4.00
   - Tomato soup: 3.50
   >>>>>>> 3441a46 (Put the soup on the menu)
   ```

   Remember, the sides are swapped in a rebase (see
   [Ours and theirs are swapped](#ours-and-theirs-are-swapped)): `HEAD` is
   main's version, with Ada's new price. Your commit is the bottom part.

5. Open `menu.md` in the editor (`code menu.md`). Make the Food part say:

   ```
   ## Food

   - Cheese toastie: 4.20
   - Tomato soup: 3.50
   ```

   Ada's toastie line, your soup line, and no marker lines. Save. Check with
   `cat menu.md`.

6. Mark it solved and carry on:

   ```bash
   git add menu.md
   git rebase --continue
   ```

   Git opens the editor with the message "Put the soup on the menu". Keep it:
   close the tab (in Vim, `:wq`). Git prints `Successfully rebased`.

7. Check, and hand it in:

   ```bash
   git log --oneline --graph --all
   cat menu.md
   git bundle create ../../work/git-rebase/answer.bundle --all
   cd ../..
   uv run course check git-rebase
   ```

8. Commit your `work/git-rebase/` folder (the bundle, the quiz and its
   README), then push:

   ```bash
   git add -A
   git commit -m "git-rebase: tidy the soup branch"
   git push
   ```

That completes the module. Task 5 is optional.

### Task 5: Move a stray commit to its own branch

*Optional.* "Add the wifi details" has nothing to do with soup. Give it its own
branch, made from `main`, then drop it from `soup`. Copy first, drop second,
so the commit is never lost.

1. Find its hash:

   ```bash
   cd .scenarios/git-rebase
   git log --oneline main..soup
   ```

2. Make a `wifi` branch from `main` and copy the commit onto it with
   cherry-pick (from the undo module), using that hash:

   ```bash
   git switch -c wifi main
   git cherry-pick <hash>
   git log --oneline -2
   ```

   `git switch -c wifi main` makes a new branch called `wifi` that starts
   from `main` (the second name is where it starts; without it, the new
   branch starts from the branch you're on). `git log --oneline -2` shows
   only the newest 2 commits.

   `wifi` now has one commit on top of `main`: "Add the wifi details".

3. Drop it from `soup`:

   ```bash
   git switch soup
   git rebase -i main
   ```

   Change `pick` to `drop` on the "Add the wifi details" line. Save and close.

4. Check, hand it in, then commit and push:

   ```bash
   git log --oneline --graph --all
   git bundle create ../../work/git-rebase/answer.bundle --all
   cd ../..
   uv run course check git-rebase
   git add -A
   git commit -m "git-rebase: move the wifi commit"
   git push
   ```

## What you built

![On a calm evening the glowing trunk holds one straight column, main's lanterns and then four neat bright lanterns, the first with a pot of soup and a blank signpost beside the top one, while six dim but whole lanterns still hang on an old bough off to the side, the way your soup branch now sits as four tidy commits on top of main and your old Friday commits are left behind.](images/what-you-built.webp)

Your `soup` branch is the top of that column: four commits in a straight line
on top of `main`, which now has Ada's prices merged in. "fix typo" and "oops"
are melded into the commits they repaired, "wip" and "menu" have names that
say what they do, and the clash over the toastie's price was settled while
your commits were replayed. The six dim lanterns are your Friday commits as
you first made them: nothing points at them any more, but `git reflog soup`
still knows the way. If you did Task 5, "Add the wifi details" hangs on its
own `wifi` branch instead, and `soup` is down to three.

**Something to think about:** an AI coding agent works on a branch for an
afternoon and leaves thirty small commits, some called "try again" and
"revert that". Before it goes up for review, would you squash them into one,
tidy them into a few, or leave them exactly as they happened? What does a
reviewer gain from the tidy version, and what would you lose if, a month
later, you needed to find which step broke something?
