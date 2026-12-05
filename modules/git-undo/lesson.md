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

## The reflog: Git's flight recorder

Every time HEAD moves (commit, reset, checkout, merge), Git writes a line in the
**reflog**:

```bash
git reflog
```

```
b8977e2 HEAD@{0}: commit: Add dessert
eaff69c HEAD@{1}: reset: moving to HEAD~1
9021976 HEAD@{2}: commit: Add secret sauce
eaff69c HEAD@{3}: commit (initial): Start the recipe
```

Reading bottom to top tells the story. The commit hash next to "Add secret
sauce" is your lost commit, and you can use it like any other commit:
`git show 9021976`. (This is the reflog of your practice repo, so you'll see
these exact hashes there. In your own projects they'll be different.)

Facts worth knowing:
- The reflog is **local**. It's never pushed, and a fresh clone has an empty one.
- Entries expire. Entries for commits no longer on any branch (like your lost
  commit) are kept for 30 days by default; the rest for 90. After that, Git may
  clean the lost commits up for good, so rescue them soon.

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

### If a cherry-pick hits a conflict

A *conflict* means both commits changed the same lines, and Git can't decide
which to keep. It stops and marks the spot in the file:

```
<<<<<<< HEAD
- 1 onion
=======
- 2 onions
>>>>>>> 9021976 (Add secret sauce)
```

The part above `=======` is what your branch has; the part below is what the
picked commit wants. To finish:

1. Edit the file so it says what you want, and delete the three marker lines.
2. `git add <file>`
3. `git cherry-pick --continue`. Git opens an editor with the commit message;
   save and close it to finish.

Changed your mind? `git cherry-pick --abort` puts everything back as it was
before the cherry-pick.

(You won't hit a conflict in this module's project, but you will in real work.)

## Everyday undos

The reflog rescues lost commits. Most undos are smaller, and each has its own
command:

| You want to… | Command |
|---|---|
| Throw away unsaved-to-Git edits to a file | `git restore <file>` |
| Unstage a file (keep the edits) | `git restore --staged <file>` |
| Fix the message or add a forgotten file to your **last** commit (not yet pushed) | `git commit --amend` |
| Undo the last commit but keep its changes staged | `git reset --soft HEAD~1` |
| Undo a commit that's **already pushed**, safely | `git revert <hash>` (adds a new commit that reverses it) |

Rule of thumb: never rewrite history (amend, reset) on commits you've already
pushed and shared. Use `revert` instead.

## Sending history as a file: git bundle

A **bundle** packs commits and branches into a single file that anyone can
clone, like a repository in an envelope:

```bash
git bundle create answer.bundle main   # pack the main branch
git clone answer.bundle checked-copy   # unpack it anywhere
```

The course checks your Git surgery by reading your bundle.

## Moving around in the terminal

This project happens in a second repository inside your course folder, so you'll
move between folders. Four commands:

| Command | What it does |
|---|---|
| `pwd` | Prints the folder you're in ("print working directory") |
| `cd <folder>` | Moves into a folder, e.g. `cd .scenarios/git-undo` |
| `cd ../..` | Moves up two folders (`..` means "the folder above") |
| `cat <file>` | Prints a file's contents, e.g. `cat recipe.md` |

Git commands act on the repository of the folder you're in. Inside
`.scenarios/git-undo` you're working on the practice repo; back in the course
folder you're working on your course repo.

## Your project

```bash
uv run course start git-undo
cd .scenarios/git-undo
```

Someone on your team added the secret sauce to the soup recipe, then ran
`git reset --hard HEAD~1` by mistake, then committed a dessert. The sauce is
gone from `main`.

1. Look around with `git log --oneline` and `cat recipe.md`. The sauce is missing.
2. Find the lost commit with `git reflog`.
3. Bring the sauce back onto `main` **without losing the dessert**.
4. Check with `git log --oneline`: you should see the recipe start, the dessert
   *and* the secret sauce.
5. Create your answer bundle and go back to the course folder:

   ```bash
   git bundle create ../../work/git-undo/answer.bundle main
   cd ../..
   ```

   Run `pwd` first if you're unsure where you are: it should end in
   `.scenarios/git-undo`. If you change the practice repo later, make the
   bundle again.

   Messed up the practice repo? From the course folder, run
   `uv run course start git-undo --reset-scenario` for a fresh one.

6. Answer the quiz in `work/git-undo/quiz.yaml`, then check:

   ```bash
   uv run course check git-undo
   ```

7. Commit your bundle and quiz answers, then push:

   ```bash
   git add -A
   git commit -m "git-undo: rescue the secret sauce"
   git push
   ```
