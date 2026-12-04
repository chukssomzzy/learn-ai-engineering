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
9c1d2e4 HEAD@{0}: commit: Add dessert
5b7f0a1 HEAD@{1}: reset: moving to HEAD~1
e3a9c88 HEAD@{2}: commit: Add secret sauce
5b7f0a1 HEAD@{3}: commit (initial): Start the recipe
```

Reading bottom to top tells the story. The commit hash next to "Add secret
sauce" is your lost commit, and you can use it like any other commit:
`git show e3a9c88`.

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

If the cherry-pick hits a *conflict* (both commits changed the same lines),
Git stops and asks you to fix the file, then `git add` it and run
`git cherry-pick --continue`.

## Sending history as a file: git bundle

A **bundle** packs commits and branches into a single file that anyone can
clone, like a repository in an envelope:

```bash
git bundle create answer.bundle main   # pack the main branch
git clone answer.bundle checked-copy   # unpack it anywhere
```

The course checks your Git surgery by reading your bundle.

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

6. Answer the quiz, then `uv run course check git-undo`, commit and push.
