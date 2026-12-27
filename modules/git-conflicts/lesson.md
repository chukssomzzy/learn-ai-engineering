# Merge conflicts

In the last module you merged branches, and Git joined the work for you. Most
of the time it can. This module is about the times it can't: a **merge
conflict**. Conflicts look alarming the first time, but they're routine. Git
just stops and asks you a question, and you answer it by editing a file.

## Why conflicts happen

When you merge, Git looks at three versions of each file: the version where
the two branches split (the *common ancestor*), your branch's version, and the
other branch's version. Then it combines the changes:

- A line changed on only one side? Git takes the change.
- Changes in different places on each side? Git takes both.
- **The same lines changed on both sides, in different ways?** Git can't know
  which one you want. That's a conflict.

![Two boughs, amber and teal, loop out from a glowing trunk and bring their lanterns back to a new open lantern whose tiny garden already holds everything the two sides agree on and the birdbath the teal side added, all but one flowerbed where both plantings sit side by side between little marker stakes while an explorer kneels to choose, the way Git merges every change it can on its own and stops only where both branches changed the same lines, leaving both versions marked for you to decide.](images/one-bed-to-decide.webp)

Changes on lines **right next to each other** count as the same place, so they
can conflict too. If you change line 2 and a teammate changes line 3, Git
stops and shows both lines from each side, including the one you didn't touch.
Nobody did anything wrong: Git just won't guess when edits touch.

```
                 ┌── main:  "- half a teaspoon of chilli flakes"
"- 1 teaspoon" ──┤
                 └── spicy: "- 3 teaspoons of chilli flakes"
```

Both branches changed the chilli line, so Git can't choose. It's not an error
and nothing is broken: two people made different decisions about the same
line, and a human has to pick.

The same happens when both sides **add** different lines in the same place.
Git doesn't know whether you want one, the other, or both, and in which order.

## What Git does when it can't merge

Git merges everything it can and stops at the conflicts:

```bash
git merge spicy
```

```
Auto-merging chilli.md
CONFLICT (content): Merge conflict in chilli.md
Automatic merge failed; fix conflicts and then commit the result.
```

Now you're **in the middle of a merge**. No merge commit has been made yet.
`git status` tells you so, and lists the files that need you:

```bash
git status
```

```
On branch main
You have unmerged paths.
  (fix conflicts and run "git commit")
  (use "git merge --abort" to abort the merge)

Unmerged paths:
  (use "git add <file>..." to mark resolution)
	both modified:   chilli.md
```

"Unmerged paths" are the files with conflicts. "both modified" means both
branches changed it. Notice that `git status` also tells you your two ways out:
fix and commit, or abort.

## Reading conflict markers

Git writes both versions into the file, between three **marker lines**:

```
- 1 onion
<<<<<<< HEAD
- half a teaspoon of chilli flakes
=======
- 3 teaspoons of chilli flakes
>>>>>>> spicy

## Method
```

- `<<<<<<< HEAD` starts the conflict. The lines after it are **your** version:
  the branch you're on (`HEAD`, here `main`).
- `=======` separates the two versions.
- The lines after it, up to `>>>>>>> spicy`, are **their** version: the branch
  you're merging in (`spicy`).

Everything outside the markers (like `- 1 onion` and `## Method`) merged fine.
Only the part between `<<<<<<<` and `>>>>>>>` needs you.

### Ours and theirs

In a merge, Git and its tools use two names for the sides:

| Name | Also called | In `git switch main` then `git merge spicy` |
|---|---|---|
| **ours** | HEAD, "current" | `main`: the branch you're on |
| **theirs** | "incoming" | `spicy`: the branch you're merging in |

A way to remember it: you're standing on *your* branch, and *their* work is
coming in.

**During a rebase the names swap.** Everything above is about `git merge`. In
the remotes module you'll use `git pull --rebase`, which works the other way
round: Git first goes to the other people's work, then replays *your* commits
on top of it. So when a rebase stops with a conflict, ours/HEAD/"current" is
**their** work, and theirs/"incoming" is **your** commit. For example, say you
made the spicy change as a commit on your own `main`, then ran
`git pull --rebase` to bring in Ada's work. The conflict looks like this:

```
<<<<<<< HEAD
- half a teaspoon of chilli flakes
=======
- 3 teaspoons of chilli flakes
>>>>>>> 5bfaeff (Make it spicy)
```

The `HEAD` side is Ada's line, the work you pulled. Your own line is at the
bottom, labelled with your commit (its hash and message) instead of a branch
name. That label, and `git status` saying `You are currently rebasing`, tell
you you're in a rebase. Decide by reading the lines, not the labels. (You
finish a rebase with `git rebase --continue`, not `git commit`; the remotes
module shows how.)

## Resolving a conflict

Resolving means editing the file until it says what you want, with no markers
left. You have three choices for each conflict:

1. **Keep one side.** Delete the other side's lines.
2. **Keep both.** Keep both sides' lines, in the order you want.
3. **Write something new.** Sometimes neither side is right on its own, and
   you write a line that combines them.

Whichever you choose, **delete the three marker lines** (`<<<<<<<`, `=======`
and `>>>>>>>`). Git doesn't remove them for you, and a file with markers in it
is broken: a recipe with `=======` in the middle, or a Python file that won't
even run.

For example, to keep the spicy side, the end result is just:

```
- 1 onion
- 3 teaspoons of chilli flakes

## Method
```

Save the file. Then check that no markers are left: `cat chilli.md` prints the
file so you can look, and `git diff --check` searches it for you (see
[Seeing what's left](#seeing-whats-left-git-status-and-git-diff)).

## Finishing the merge

Two commands finish the merge:

```bash
git add chilli.md
git commit --no-edit
```

1. `git add <file>` tells Git "this conflict is solved". It moves the file out
   of "Unmerged paths". (`git add` doesn't check for leftover markers: it
   trusts you. That's why you look first, with `cat` and `git diff --check`.)
2. `git commit` makes the **merge commit**, the one with two parents, exactly
   like a merge without conflicts. Git has already written its message, `Merge
   branch 'spicy'`, and `--no-edit` keeps it without opening a text editor.

`git merge --continue` does the same as `git commit` here, but it always opens
a text editor so you can change the message. If that happens, see the hints.

When there are several conflicted files, fix them all and `git add` each one
before you commit. `git status` says `All conflicts fixed but you are still
merging` when you're ready.

## Seeing what's left: git status and git diff

During a merge, these commands tell you where you are:

- `git status` lists the files still in conflict ("Unmerged paths"), the files
  you've already fixed and added, and the way out.
- `git diff` shows the files you haven't `git add`-ed yet, with their
  conflicts:

```
diff --cc chilli.md
@@@ -7,7 -7,7 +7,11 @@@ Serves 6
  - 2 tins of kidney beans
  - 1 tin of chopped tomatoes
  - 1 onion
++<<<<<<< HEAD
 +- half a teaspoon of chilli flakes
++=======
+ - 3 teaspoons of chilli flakes
++>>>>>>> spicy
```

It has two columns of `+` signs, one per side, because a merge has two
parents. You don't need to decode them: the marker lines show you the same
thing.

But `git diff` **can't tell you a file is fixed**. It only knows whether
you've added it:

- A file you fixed but haven't added yet still shows up: at least its
  `diff --cc` line, often with the lines you kept.
- A file you've added drops out of `git diff`, **even if it still has markers
  in it**. Empty output only means "everything is added".

To look for leftover markers, use `git diff --check`, **before** `git add`:

```bash
git diff --check
```

```
chilli.md:10: leftover conflict marker
chilli.md:12: leftover conflict marker
chilli.md:14: leftover conflict marker
```

Each line names a file and a line number that still has a marker. When the
markers are all gone it prints nothing. To check just one file, name it:
`git diff --check chilli.md`. (It also points out spaces left at the end of a
line. Those are harmless, but you can delete them.)

Already ran `git add`? Then add `--cached`, which means "look at what I've
added":

```bash
git diff --cached --check
```

It lists markers the same way if they went in with the `git add`, and prints
nothing if the added files are clean. If it lists any, open the file, delete
them, save, and `git add` it again.

## Backing out: git merge --abort

Started a merge and you're not ready to deal with it? Or made a mess of the
file and want to start again?

```bash
git merge --abort
```

This puts everything back exactly as it was before you ran `git merge`: no
markers, no half-merged files. Run the merge again whenever you're ready.

It only works **while the merge is still going** (before you commit). After
the merge commit is made, there's nothing to abort.

## When the markers got committed

The most common slip: you `git add` and `git commit` with the marker lines
still in the file. Git won't stop you. The merge is now over, so
`git merge --abort` says there's no merge to abort.

The fix is an ordinary commit. Open the file, keep the lines you want, delete
the marker lines, save, then:

```bash
git commit -am "Remove conflict markers"
```

The merge commit stays in history, and the new commit cleans up after it.

## Resolving in VS Code

You don't have to delete markers by hand. When you open a file with conflicts
in VS Code (or Codespaces), it colours the two sides and shows small clickable
links above each conflict:

**Accept Current Change** | **Accept Incoming Change** | **Accept Both Changes** | **Compare Changes**

- **Accept Current Change** keeps *your* side (HEAD, the branch you're on).
- **Accept Incoming Change** keeps *their* side (the branch you're merging in).
- **Accept Both Changes** keeps both, one after the other.

That's for a merge. During a rebase (`git pull --rebase`) Current and Incoming
swap, as in [Ours and theirs](#ours-and-theirs): **Accept Current Change**
keeps the work you pulled, and **Accept Incoming Change** keeps your own
commit.

Each one deletes the markers for you. For the third kind of resolution, writing
something new, just edit the lines yourself. Then save, and finish in the
terminal with `git add` and `git commit --no-edit` as usual. Whichever way you
resolve, check the file before you add it.

## Avoiding conflicts

You can't avoid conflicts completely, but you can make them rare and small:

- **Make small, focused commits** and merge them soon. A branch that lives for
  a day touches a few lines; one that lives for a month touches everything.
- **Bring others' work in often.** Merge `main` into your branch regularly
  (and, once you share work through GitHub, `git pull` often), so you meet
  each conflict while it's small.
- **Don't mix big reformatting with real changes.** Re-indenting a whole file
  changes every line, so it conflicts with everyone.
- **Talk to each other.** If two people know they're editing the same file,
  they can agree who does what.

## Handing in your work: git bundle

The course checks your merges by reading your practice repo's history. That
repo isn't part of your course repo, so you hand it in as a **bundle**: one
file that packs commits and branches, like a repository in an envelope, which
anyone can clone:

```bash
git bundle create answer.bundle main   # pack the main branch
git clone answer.bundle checked-copy   # unpack it anywhere
```

A bundle is a snapshot. If you change the practice repo afterwards, make the
bundle again.

## Moving between the two repos

This project happens in a second repository inside your course folder, so
you'll move between folders:

| Command | What it does |
|---|---|
| `pwd` | Prints the folder you're in |
| `cd .scenarios/git-conflicts` | Moves into the practice repo (from the course folder) |
| `cd ../..` | Moves up two folders: back to the course folder (`..` means "the folder above") |
| `cat <file>` | Prints a file, e.g. `cat chilli.md` |
| `ls <folder>` | Lists the files in a folder (just `ls` for the folder you're in) |

Git commands act on the repository of the folder you're in. Inside
`.scenarios/git-conflicts` you're working on the practice repo; back in the
course folder you're working on your course repo. `uv run course ...`
commands only work from the course folder.

## Your project

Two cooks, Ada and Bo, share a recipe for bean chilli. Ada works on `main`.
Bo tried out four ideas, each on its own branch, while Ada kept changing the
same recipe. Now every one of Bo's branches conflicts with `main`. You'll
settle the dispute, one merge per task, all in the same practice repo.

Start the module from the course folder:

```bash
uv run course start git-conflicts
```

This creates your files in `work/git-conflicts/` and the practice repo in
`.scenarios/git-conflicts/`.

**Answer the quiz first**, in `work/git-conflicts/quiz.yaml`, then run
`uv run course check git-conflicts`. The tasks are only checked once the quiz
passes. Wrong answers come with a link to the section to re-read.

Messed up the practice repo? From the course folder, run
`uv run course start git-conflicts --reset-scenario` for a fresh one. Your
files in `work/git-conflicts/` are kept, but your merges are gone, so redo the
tasks and make the bundle again.

### Task 1: Resolve your first conflict

Bo thinks the chilli should be spicy; Ada made it mild. Merge Bo's `spicy`
branch into `main` and pick one.

1. Go into the practice repo, check where you are, and look around:

   ```bash
   cd .scenarios/git-conflicts
   pwd
   git log --oneline --graph --all
   ```

   The path should end in `.scenarios/git-conflicts`. The graph shows Ada's
   four commits on `main` and Bo's four branches, all starting from
   "Start the chilli recipe":

   ```
   * a7658a5 Say how long to fry the onion
   * d7657bb It serves 6, and needs limes
   * 2ae5d67 Serve it with rice
   * a77714e Make it mild
   | * 8496404 Say how long to simmer
   |/
   | * ce72456 Scale it up for the party
   |/
   | * a4ec892 Serve it with tortilla chips
   |/
   | * 23f23bc Make it spicy
   |/
   * 1090c00 Start the chilli recipe
   ```

2. Make sure you're on `main`, then merge `spicy`:

   ```bash
   git switch main
   git merge spicy
   ```

   Git says `CONFLICT (content): Merge conflict in chilli.md`. That's expected.

3. Look at the conflict:

   ```bash
   git status
   cat chilli.md
   ```

   `chilli.md` is under "Unmerged paths", and the file has the conflict from
   [Reading conflict markers](#reading-conflict-markers).

4. Open `.scenarios/git-conflicts/chilli.md` in the editor (in Codespaces,
   `code chilli.md` opens it). Keep **one** chilli line, either Bo's
   `- 3 teaspoons of chilli flakes` or Ada's `- half a teaspoon of chilli
   flakes` (the check accepts either; this lesson goes with spicy), and delete
   the other line and all three marker lines. Or click **Accept Incoming
   Change** (spicy) or **Accept Current Change** (mild). Save, then check
   there are no markers left:

   ```bash
   cat chilli.md
   git diff --check
   ```

   `git diff --check` prints nothing when the markers are gone. If it lists
   `leftover conflict marker` lines, go back to the file and delete them.

5. Finish the merge and look at the result:

   ```bash
   git add chilli.md
   git commit --no-edit
   git log --oneline --graph
   ```

   The newest commit is `Merge branch 'spicy'`, with two lines joining into it.

6. Hand in your work as a bundle, then go back to the course folder and check:

   ```bash
   git bundle create ../../work/git-conflicts/answer.bundle main
   ls ../../work/git-conflicts
   cd ../..
   uv run course check git-conflicts
   ```

   Run `pwd` first if you're unsure where you are: the bundle command only
   works from inside `.scenarios/git-conflicts`. `ls ../../work/git-conflicts`
   should list `answer.bundle`.

   Task 1 should get a ✓. (Task 2 fails for now: that's next.)

### Task 2: Keep both changes

Ada wants to serve the chilli with rice; Bo with tortilla chips. Both added a
line at the end of the recipe, in the same place. This time the right answer
is to keep **both**.

1. Go back into the practice repo and merge `sides`:

   ```bash
   cd .scenarios/git-conflicts
   git merge sides
   ```

2. Look at the end of the recipe:

   ```bash
   cat chilli.md
   ```

   ```
   ## To serve

   - a spoon of soured cream
   <<<<<<< HEAD
   - a bowl of rice
   =======
   - tortilla chips
   >>>>>>> sides
   ```

3. In the editor, delete **only** the three marker lines, so both new lines
   stay (or click **Accept Both Changes**). Save. The end of `chilli.md` is
   now:

   ```
   ## To serve

   - a spoon of soured cream
   - a bowl of rice
   - tortilla chips
   ```

4. Check, finish the merge, and make the bundle again:

   ```bash
   cat chilli.md
   git diff --check
   git add chilli.md
   git commit --no-edit
   git bundle create ../../work/git-conflicts/answer.bundle main
   cd ../..
   uv run course check git-conflicts
   ```

   If `git diff --check` lists any markers, fix the file before you
   `git add` it.

### Task 3: A conflict across two files

Bo is cooking for a party, so the `party` branch changes how many people it
serves **and** adds to the shopping list. Ada changed both files too. This
merge stops with conflicts in two files, and each needs a different answer.

1. Go into the practice repo, start the merge, and see what's in conflict:

   ```bash
   cd .scenarios/git-conflicts
   git merge party
   git status
   ```

   Both `chilli.md` and `shopping.md` are under "Unmerged paths".

2. Practise backing out first. Abort the merge and check that everything is
   back to normal:

   ```bash
   git merge --abort
   git status
   ```

   `git status` says `nothing to commit, working tree clean`: no merge, no
   markers. Now start it again for real:

   ```bash
   git merge party
   ```

3. **chilli.md**: the conflict is at the top, between Ada's `Serves 6.` and
   Bo's `Serves 12.`. It's for the party, so keep `Serves 12.` and delete
   `Serves 6.` and the marker lines. The top of the file is now:

   ```
   # Bean chilli

   Serves 12.
   ```

   Save, check this one file for markers, then mark it as solved and see
   what's left:

   ```bash
   git diff --check chilli.md
   git add chilli.md
   git status
   ```

   `git diff --check chilli.md` prints nothing. (Without the file name it
   would also list `shopping.md`'s markers, which you haven't fixed yet.)
   `chilli.md` is now under "Changes to be committed", and `shopping.md` is
   still under "Unmerged paths". `git diff` now shows only `shopping.md`,
   because it's the only file you haven't added.

4. **shopping.md**: Ada added limes and Bo added paper bowls. You need both
   for the party, so keep both lines and delete the marker lines. The file is
   now:

   ```
   # Shopping list

   - 2 tins of kidney beans
   - 1 tin of chopped tomatoes
   - 1 onion
   - 2 limes
   - 12 paper bowls
   ```

5. Save, check both files, finish the merge, and make the bundle again:

   ```bash
   cat chilli.md shopping.md
   git add shopping.md
   git diff --cached --check
   git status
   git commit --no-edit
   git bundle create ../../work/git-conflicts/answer.bundle main
   cd ../..
   uv run course check git-conflicts
   ```

   Both files are added now, so `git diff --cached --check` checks them both
   and should print nothing. Before the commit, `git status` says `All
   conflicts fixed but you are still merging`.

6. Commit your `work/git-conflicts/` folder (the bundle, the quiz and its
   README), then push:

   ```bash
   git add -A
   git commit -m "git-conflicts: settle the recipe dispute"
   git push
   ```

That completes the module. Task 4 is optional.

### Task 4: Combine two edits into one line

*Optional.* Both cooks improved the same sentence in "## Method": Ada said how
long to fry the onion, Bo said how long to simmer. Each kept the other's old
wording, so neither side is right on its own. This time you write a new line
that combines both edits.

1. Merge `timings` and look at the conflict:

   ```bash
   cd .scenarios/git-conflicts
   git merge timings
   cat chilli.md
   ```

   ```
   ## Method

   <<<<<<< HEAD
   Fry the onion for 5 minutes. Add the beans, tomatoes and chilli, then simmer.
   =======
   Fry the onion. Add the beans, tomatoes and chilli, then simmer for 30 minutes.
   >>>>>>> timings
   ```

2. Replace all five lines (both sentences and the three markers) with this one
   sentence, which has both timings. Save.

   ```
   Fry the onion for 5 minutes. Add the beans, tomatoes and chilli, then simmer for 30 minutes.
   ```

   None of the VS Code buttons can do this one: edit the text yourself.

3. Check, finish the merge, and make the bundle again:

   ```bash
   cat chilli.md
   git diff --check
   git add chilli.md
   git commit --no-edit
   git log --oneline --graph
   git bundle create ../../work/git-conflicts/answer.bundle main
   cd ../..
   uv run course check git-conflicts
   ```

   The graph now shows four merge commits, one for each of Bo's branches.

4. Commit and push:

   ```bash
   git add -A
   git commit -m "git-conflicts: combine the timings"
   git push
   ```

## What you built

![On a calm evening three closed lanterns climb the glowing trunk, each tied by one cord to the trunk below and one to a short teal bough, their tiny gardens whole with every flowerbed planted, one with a single kind of plant, one with two kinds side by side and the top one with two beds, while an explorer rests beside a bundle of pulled-up marker stakes, the way your three merges brought Bo's branches into main with every conflict decided and no markers left.](images/what-you-built.webp)

Your practice repo's `main` is that column. Each of Bo's branches came back in
a merge commit with two parents: Ada's work below it and Bo's branch beside it.
Git joined every change that only one cook had made, and you settled the rest.
In `spicy` you kept the side you picked, in `sides` you kept both, and in
`party` each of the two files got its own answer. No marker lines are left,
because `git diff --check` saw to that. If you did Task 4, a fourth merge sits
on top, holding the one sentence you wrote yourself from both timings.
`answer.bundle` packs the whole history into one file the course can read.

**Something to think about:** Git compares lines, not meaning. Suppose one
cook changed the top of the recipe to `Serves 12.`, and the other, on a line
far away, halved the beans. Git would merge both without a word. Can a merge
with no conflicts still be wrong? What could catch it before the party: you,
a teammate reading the change, or a test?
