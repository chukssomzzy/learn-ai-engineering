# Undo anything: reflog and cherry-pick

You've written real code now, so you have something worth protecting. This
module is about the scariest moment in Git, "I've lost my work!", and why it's
almost never true.

## HEAD and branches are just pointers

A **branch** (like `main`) is a label pointing at one commit. **HEAD** points
at the branch you're on. When you commit, Git makes the new commit and moves the
branch label forward to it.

```
A ── B ── C   ◄── main ◄── HEAD
```

Commits don't belong to branches. A branch just points at the newest commit,
and the older ones are reachable by following parents back.

## git reset --hard moves the pointer

`git reset --hard <commit>` moves the current branch to `<commit>` **and**
makes your files match it. `HEAD~1` means "one commit before HEAD".

```
before:  A ── B ── C   ◄── main
git reset --hard HEAD~1
after:   A ── B        ◄── main      (C still exists, but nothing points at it)
```

Commit C isn't deleted. It's *unreachable*: `git log` no longer shows it.
Any uncommitted changes in your files, though, are really gone. That's why
`--hard` is dangerous: commit often.

![Three lanterns hang up a glowing trunk with a blank brass signpost now beside the middle one, while the top lantern still hangs whole but dim in shadow and an explorer's glowing thread loops past all three, the way reset moves the branch back and leaves the newer commit in place where only the reflog still leads to it.](images/nothing-is-lost.webp)

The signpost is `main`. `reset` slides it down; the top lantern still hangs
where it was, just dark, because nothing points at it any more. The
explorer's thread, which passes everywhere they've been, is the reflog.

## The reflog: Git's flight recorder

Every time HEAD moves (commit, reset, checkout, merge), Git writes a line in the
**reflog**:

```bash
git reflog
```

```
b8977e2 HEAD@{0}: checkout: moving from garnish to main
3f51c5d HEAD@{1}: commit: Add a basil garnish
b8977e2 HEAD@{2}: checkout: moving from main to garnish
b8977e2 HEAD@{3}: commit: Add dessert
eaff69c HEAD@{4}: reset: moving to HEAD~1
9021976 HEAD@{5}: commit: Add secret sauce
eaff69c HEAD@{6}: commit (initial): Start the recipe
```

The newest line is at the top, so read it bottom to top to follow the story:
the recipe was started, the secret sauce was committed, then `reset` moved back
one commit (leaving the sauce behind), then the dessert was committed. After
that, someone switched to a branch called `garnish`, committed a basil garnish
there, and switched back to `main` (the two `checkout` lines).

The 7 characters at the start of each line are a commit's **hash**, its short
ID. The hash next to "Add secret sauce" is your lost commit, and you can use it
like any other commit: `git show 9021976`. (This is the reflog of your practice
repo, so you'll see these exact hashes there. In your own projects they'll be
different.)

The reflog rescues **deleted branches** too. `git branch -D garnish` deletes
the label, not the commits, so the garnish commit (`3f51c5d`) is still there.

Facts worth knowing:
- The reflog is **local**. It's never pushed, and a fresh clone has an empty one.
- Entries expire. Entries for commits no longer on any branch (like your lost
  commit) are kept for 30 days by default; the rest for 90. After that, Git may
  clean the lost commits up for good, so rescue them soon.
- The `HEAD@{5}` numbers count back from now, so they shift every time HEAD
  moves. The hashes never change: use those.

## Bringing a commit back: cherry-pick

`git cherry-pick <hash>` takes the changes a commit made and applies them as a
**new** commit on top of your current branch, with the same message.

```
main:  A ── D              lost: A ── C
git cherry-pick C
main:  A ── D ── C'        (C' has C's changes and message, but a new hash)
```

This keeps everything on `main` (D) **and** recovers C's work. Compare that with
`git reset --hard C`, which would bring C back but throw D away.

![An explorer on a ladder hangs a new lantern at the top of the column whose tiny garden keeps the rose arbour from the lantern below and gains a coral flowerbed copied from a dim lost lantern hanging to one side, which keeps its own, the way cherry-pick adds a lost commit's changes as a new commit and leaves the original where it was.](images/a-copy-on-top.webp)

The dim lantern is C, and the new one at the top is C': the same change and
the same message, in a new lantern with its own hash. D stays where it is.

### If a cherry-pick hits a conflict

A *conflict* means both your branch and the picked commit changed the same
lines, and Git can't decide which to keep. It stops, says `CONFLICT`, and marks
the spot in the file:

```
<<<<<<< HEAD
- 1 onion
=======
- 2 onions
>>>>>>> a1b2c3d (Use two onions)
```

The part between `<<<<<<<` and `=======` is what your branch has. The part
between `=======` and `>>>>>>>` is what the picked commit wants. To finish:

1. Open the file and make it say what you want: keep one side, the other, or
   both. Then delete the three marker lines (`<<<<<<<`, `=======`, `>>>>>>>`).
2. `git add <file>` tells Git the conflict is solved.
3. `git cherry-pick --continue --no-edit` makes the commit with the original
   message. (`--no-edit` stops Git from opening a text editor to change it.)

Changed your mind? `git cherry-pick --abort` puts everything back as it was
before the cherry-pick.

Both `--continue` and `--abort` only work while the cherry-pick is still
stopped. If you already finished it with the markers still in the file (Git
says `no cherry-pick or revert in progress`), just fix the file and make a
normal commit: delete the marker lines, save, then
`git commit -am "Remove conflict markers"`.

You'll solve a real conflict in Task 3 of the project.

## Everyday undos

The reflog rescues lost commits. Most undos are smaller, and each has its own
command:

| You want to… | Command |
|---|---|
| Throw away a file's edits you haven't staged | `git restore <file>` |
| Unstage a file (keep the edits) | `git restore --staged <file>` |
| Fix the message or add a forgotten file to your **last** commit (not yet pushed) | `git commit --amend` |
| Undo the last commit but keep its changes staged | `git reset --soft HEAD~1` |
| Undo a commit that's **already pushed**, safely | `git revert <hash>` (adds a new commit that reverses it) |
| Take a secret or a too-big file out of commits you **haven't pushed yet** | `git reset --soft origin/main`, then unstage the file, ignore it and commit again ([below](#a-secret-or-a-too-big-file-in-unpushed-commits)) |

Rule of thumb: never rewrite history (amend, reset) on commits you've already
pushed and shared. Use `revert` instead.

But `revert` only **hides** a change. It adds a new commit that undoes the old
one, and the old commit stays in history, along with anything that was in it.
So `revert` does not remove a password, an API key or a huge file. Once one has
been pushed, treat a secret as leaked and replace it.

### A secret or a too-big file in unpushed commits

GitHub can refuse a push for two reasons you can fix here: a commit holds a
secret such as an API key (`Push cannot contain secrets`), or a file over
100 MiB (`GH001: Large files detected`). Deleting the file and committing again
does **not** help. Your push still carries the earlier commit that has the file
in it. You need to rewrite your commits that haven't been pushed yet, so the
file was never in them.

Say the file is `.env`, and you are on `main`. `git status` says
`Your branch is ahead of 'origin/main' by 2 commits`: those 2 commits are the
unpushed ones. Run:

```bash
git reset --soft origin/main   # undo all your unpushed commits; their changes stay staged
git restore --staged .env      # unstage the file (it stays on your disk)
echo ".env" >> .gitignore      # ignore it from now on
git add .gitignore
git commit -m "app: add the feature"
git push
```

Your unpushed commits become one new commit, without the file. On a branch you
have pushed before, use that branch's GitHub copy in the first command instead,
like `origin/add-faq`. (To keep your commits separate, you can edit or drop
just the bad one with an interactive rebase: see Module 14.)

Two warnings:

- GitHub's refusal message has a link to push the secret anyway. Don't use it.
- If the secret was ever in a pushed commit, or anywhere public, this does not
  make it safe. Delete the key and make a new one.

## Sending history as a file: git bundle

A **bundle** packs commits and branches into a single file that anyone can
clone, like a repository in an envelope:

```bash
git bundle create answer.bundle main   # pack the main branch
git clone answer.bundle checked-copy   # unpack it anywhere
```

The course checks your Git surgery by reading your bundle. A bundle is a
snapshot: if you change the repo afterwards, make the bundle again.

## Moving around in the terminal

This project happens in a second repository inside your course folder, so you'll
move between folders. Five commands:

| Command | What it does |
|---|---|
| `pwd` | Prints the folder you're in ("print working directory") |
| `cd <folder>` | Moves into a folder, e.g. `cd .scenarios/git-undo` |
| `cd ../..` | Moves up two folders (`..` means "the folder above") |
| `ls` | Lists the files in the folder you're in (names starting with a dot, like `.scenarios`, are hidden: `ls -a` shows them too) |
| `cat <file>` | Prints a file's contents, e.g. `cat recipe.md` |

Git commands act on the repository of the folder you're in. Inside
`.scenarios/git-undo` you're working on the practice repo; back in the course
folder you're working on your course repo. `uv run course ...` commands only
work from the course folder.

## Your project

Someone on your team had a bad day in the recipe repo. They added the secret
sauce to the soup, then ran `git reset --hard HEAD~1` by mistake, then committed
a dessert on top. Later they added a basil garnish on a branch called
`garnish`, and deleted that branch. You'll rescue their work in three tasks,
all in the same practice repo.

Start the module from the course folder:

```bash
uv run course start git-undo
```

This creates your files in `work/git-undo/` and the practice repo in
`.scenarios/git-undo/`.

**Answer the quiz first**, in `work/git-undo/quiz.yaml`, then run
`uv run course check git-undo`. The tasks are only checked once the quiz
passes. Wrong answers come with a link to the section to re-read.

Messed up the practice repo? From the course folder, run
`uv run course start git-undo --reset-scenario` for a fresh one. It has the
same hashes, and your files in `work/git-undo/` are kept.

### Task 1: Find the lost commit

1. Go into the practice repo and check where you are:

   ```bash
   cd .scenarios/git-undo
   pwd
   ```

   The path should end in `.scenarios/git-undo`.

2. Look around. The sauce is missing from the recipe:

   ```bash
   git log --oneline
   cat recipe.md
   ```

3. Find the lost commit:

   ```bash
   git reflog
   ```

   Find the line that says `commit: Add secret sauce`. The 7 characters at the
   start of that line are the lost commit's hash.

4. Open `work/git-undo/lost.txt` in the editor (it's empty), paste the hash on
   the first line, and save. Or write it from the terminal. You're still inside
   `.scenarios/git-undo`, two folders below the course folder, so the path
   starts with `../..`:

   ```bash
   echo 9021976 > ../../work/git-undo/lost.txt
   ```

   (From the course folder, the same thing is
   `echo 9021976 > work/git-undo/lost.txt`.) Check it from the terminal:

   ```bash
   cat ../../work/git-undo/lost.txt
   ```

5. Go back to the course folder and check:

   ```bash
   cd ../..
   uv run course check git-undo
   ```

   Task 1 should get a ✓. (Task 2 fails for now: that's next.)

### Task 2: Rescue the secret sauce

Bring the sauce back onto `main` **without losing the dessert**.

1. Go back into the practice repo and cherry-pick the lost commit, using the
   hash from `lost.txt`:

   ```bash
   cd .scenarios/git-undo
   git cherry-pick 9021976
   ```

   Don't use `git reset --hard 9021976`: it would bring the sauce back but
   throw the dessert away.

2. Check the result:

   ```bash
   git log --oneline
   cat recipe.md
   ```

   The log should show three commits: "Add secret sauce" at the top (with a new
   hash), then "Add dessert" and "Start the recipe". The recipe ends with the
   sauce line, and `dessert.md` is still there (`ls` lists it).

3. Hand in your work as a bundle, then go back to the course folder and check:

   ```bash
   git bundle create ../../work/git-undo/answer.bundle main
   ls ../../work/git-undo
   cd ../..
   uv run course check git-undo
   ```

   Run `pwd` first if you're unsure where you are: the bundle command only
   works from inside `.scenarios/git-undo`. When it works it prints nothing,
   or only a short summary, and `ls ../../work/git-undo` lists `answer.bundle`.
   If you change the practice repo later, make the bundle again.

4. Commit your `work/git-undo/` folder (`lost.txt`, the bundle, the quiz and
   its README), then push:

   ```bash
   git add -A
   git commit -m "git-undo: rescue the secret sauce"
   git push
   ```

That completes the module. Task 3 is optional.

### Task 3: Rescue the garnish and solve a conflict

*Optional.* The garnish was committed on a branch that was then deleted.
Bring it back onto `main` too. This time Git will stop with a conflict, and
you'll solve it.

1. Find the garnish commit in the reflog:

   ```bash
   cd .scenarios/git-undo
   git reflog
   ```

   Look for `commit: Add a basil garnish`. (Its `HEAD@{...}` number has changed
   since Task 2, because your cherry-pick moved HEAD. Its hash hasn't.)

2. Cherry-pick it, using its hash:

   ```bash
   git cherry-pick 3f51c5d
   ```

   Git says `CONFLICT (content): Merge conflict in recipe.md`. That's expected:
   your sauce commit and the garnish commit both added a line at the end of the
   recipe, so Git asks you which to keep.

3. Look at the conflict:

   ```bash
   git status
   cat recipe.md
   ```

4. Open `.scenarios/git-undo/recipe.md` in the editor (in Codespaces,
   `code recipe.md` opens it). Keep **both** the sauce line and the garnish
   line, and delete the three marker lines. Save. Check that no markers are
   left with `cat recipe.md`.

5. Tell Git the conflict is solved, and finish the cherry-pick:

   ```bash
   git add recipe.md
   git cherry-pick --continue --no-edit
   git log --oneline
   ```

   The log now shows four commits, with "Add a basil garnish" at the top.

6. Make the bundle again, check, then commit and push:

   ```bash
   git bundle create ../../work/git-undo/answer.bundle main
   cd ../..
   uv run course check git-undo
   git add -A
   git commit -m "git-undo: rescue the garnish"
   git push
   ```

## What you built

![At evening a column of three lanterns climbs the glowing trunk, the top one holding a rescued coral flowerbed beside a blank signpost, while two dim but whole lanterns still hang on side cords and an explorer's glowing thread reaches all five, the way you cherry-picked the lost sauce onto main and the reflog still knows where every old commit is.](images/what-you-built.webp)

Your practice repo's `main` is that column: "Start the recipe", "Add dessert",
and on top the secret sauce, brought back by `git cherry-pick` as a new commit
with a new hash. The two dim lanterns are the original sauce commit, which the
reset left behind, and the basil garnish, whose branch was deleted. Nothing
pointed at them, but they were never gone, and `git reflog` shows the way to
both. If you did Task 3, a fourth lantern with the garnish hangs at the top
too. `answer.bundle` packs the column into one file the course can read.

**Something to think about:** an AI coding agent working in your repo runs
`git reset --hard` to "clean up" before it finishes. Which of its work could
you still rescue with `git reflog`, and which would be gone for good? What
would you ask it, or yourself, to do before a risky command, so that you never
have to find out?
