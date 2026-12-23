# Branches

So far every commit you made went onto one line of history, on `main`. Real
projects have many things going on at once: a new page here, a fix there.
Branches let you work on each one separately, then bring them together when
they're ready.

## What a branch is

A branch is a **name that points at one commit**. That's all. It's a movable
label, not a copy of your files, so making one is instant and free.

![A giant ancient tree whose glowing trunk is one line of history; small explorers with lanterns walk out along amber, teal and coral boughs that split off it, and a blank brass signpost stands along each bough, the way each branch is its own line of work with a name marking where it is.](images/a-branch-is-a-path.webp)

Each bough is a line of commits. The branch is the brass signpost: a name
that marks where that line has got to, and moves on as the line grows.

Your repo already has one branch: `main`. Here's a history with three commits,
`A`, `B` and `C`, oldest first. The label `main` points at the newest:

```
A ── B ── C   ← main
```

When you make a commit, the label of the branch you're on moves forward to the
new commit. Commit `D` on `main` and you get:

```
A ── B ── C ── D   ← main
```

Make a new branch called `add-about` while you're at `C`, and commit `D` there
instead. Now two labels point at different commits:

```
A ── B ── C        ← main
           \
            D      ← add-about
```

`main` didn't move. The work on `add-about` stays out of `main` until you
decide to bring it in.

## HEAD: where you are

Git calls the branch you're on **HEAD**. Your next commit goes onto that
branch, and only that branch.

`git status` tells you where HEAD is in its first line:

```
On branch main
```

## Listing branches: git branch

```bash
git branch
```

```
  add-about
* main
```

The `*` marks the branch you're on. (If the list fills the screen, press `q`.)

## Making and switching branches: git switch

```bash
git switch -c add-about     # create a branch called add-about and switch to it
git switch main             # switch to an existing branch
```

`-c` means "create". A new branch **starts from the commit you're on right
now**. So if you want a branch that starts from `main`, switch to `main` first.
This trips people up: make `add-links` while you're on `add-about`, and
`add-links` carries all of `add-about`'s commits with it.

When you switch, Git changes the files in your folder to match the last commit
of that branch. A file that's committed only on `add-about` disappears from
your folder when you switch to `main`, and comes back when you switch to
`add-about` again. Nothing is lost: it's safe in its commit.

You'll see older commands online that do the same jobs:
`git checkout add-about` switches, and `git checkout -b add-about` creates and
switches. `git switch` is newer and clearer, so this course uses it.

(`git branch add-about` also creates a branch, but it **doesn't** switch to it:
you stay where you were, and your next commit lands on the old branch. Use
`git switch -c` instead.)

## Check git status before you switch

Changes you haven't committed don't belong to any branch yet. When you switch,
they come with you. That's handy when you started editing on the wrong branch,
and confusing when you didn't mean it.

So before every `git switch`, run:

```bash
git status
```

- **"nothing to commit, working tree clean"**: safe to switch.
- **Changes listed**: if they belong to this branch's work, commit them first.
  Otherwise they follow you to the next branch.

If switching would overwrite your uncommitted changes, Git refuses and says so:

```
error: Your local changes to the following files would be overwritten by checkout:
        work/git-branches/about.md
Please commit your changes or stash them before you switch branches.
```

Nothing has happened yet. Commit your changes (or go back and finish them),
then switch. Not ready to commit? Git's other suggestion, **stash**, is next.

### Put unfinished changes aside: git stash

`git stash` takes your uncommitted changes, saves them in a hidden shelf (the
**stash**) and gives you a clean folder again. You can then switch branches, and
get your changes back later:

```bash
git stash          # put your changes on the shelf; git status is clean again
git switch main    # now it's safe to switch, and do other work
git switch -       # come back to the branch you were on (- means "the one before")
git stash pop      # take your changes off the shelf and put them back in your files
```

- `git stash list` shows what's on the shelf. It prints lines like
  `stash@{0}: WIP on add-about: 3f9a2c1 site: add the about page`. The newest
  is `stash@{0}`.
- `git stash pop` brings back the newest stash and removes it from the shelf.
  Run it on the branch where the changes belong.
- A plain `git stash` skips brand-new files that Git doesn't track yet.
  `git stash -u` saves those too.
- A stash doesn't belong to any branch, and it's easy to forget. Pop it soon.
  If `git stash list` isn't empty, something is still waiting for you.

## Committing on a branch

Nothing new here: `git add` and `git commit` work exactly as before. The commit
goes onto the branch you're on, and only that branch's label moves.

```bash
git switch -c add-about
# ... create work/git-branches/about.md ...
git add work/git-branches/about.md
git commit -m "site: add the about page"
```

`git log --oneline` shows the history of the branch you're on.
`git log --oneline main` shows `main`'s, wherever you are.

## Merging: git merge

When a branch's work is ready, you **merge** it: you bring its commits into
another branch. A merge always goes **into the branch you're on**. So to bring
`add-about` into `main`, switch to `main` first:

```bash
git switch main
git merge add-about
```

(Run `git merge add-about` while you're on `add-about` itself and Git just says
`Already up to date.`: a branch already contains its own commits. Nothing
changes on `main`.)

Git can do a merge in two ways.

### Fast-forward

If `main` hasn't moved since you made the branch, Git doesn't need a new
commit. It just slides the `main` label forward to the branch's last commit:

```
before:  A ── B ── C        ← main
                    \
                     D      ← add-about

after:   A ── B ── C ── D   ← main, add-about
```

Git prints `Fast-forward`. Afterwards, `main`'s history looks exactly as if
you'd made `D` on `main`. The branch has left no trace.

### A merge commit

If both branches have new commits, Git can't just slide a label. It makes a
**merge commit**: a commit with **two parents**.

```
A ── B ── C ── E ─── M   ← main
           \        /
            D ──────     ← add-about
```

- The **first parent** of `M` is the commit `main` was on (`E`).
- The **second parent** is the branch you merged (`D`).

![An amber path and a teal path wind through a dusk valley and meet beside a lantern-lit stone pavilion, where two explorers greet each other; from there one wide path runs on towards you with amber and teal side by side, the way a merge commit joins two lines of work and keeps both as its parents.](images/two-paths-meet.webp)

Git writes a message for it, `Merge branch 'add-about'`, and normally opens a
text editor so you can change it. Add `--no-edit` to accept that message
without an editor:

```bash
git merge --no-edit add-about
```

If an editor opens anyway: in VS Code, close the tab. In the terminal editor
`vim` (a screen with `~` down the left side), press `Esc`, type `:wq` and
press Enter.

### Keeping the branch visible

`--no-ff` means "no fast-forward": Git makes a merge commit **even when a
fast-forward was possible**. History then shows that the work happened on a
branch, and when it came in. Many teams merge this way: GitHub's **Merge pull
request** button makes a merge commit too.

In this course, merge with both options every time:

```bash
git merge --no-ff --no-edit add-about
```

Git prints `Merge made by the 'ort' strategy.` and the list of files that came
in.

## Seeing the branch graph

`git log --oneline` shows one line of history. To see every branch and how they
join, add two options:

```bash
git log --oneline --graph --all
```

- `--graph` draws the lines between commits.
- `--all` shows every branch, not only the one you're on.

Here's a real one, from a repo set up like yours, just after merging
`add-about` into `main` in Task 2. Your hashes will differ, and so will your
older commits from earlier modules:

```
*   40856e9 (HEAD -> main) Merge branch 'add-about'
|\
| * 53acf57 (add-about) site: add the about page
|/
* b511c3b git-branches: start the module
* d66d5ab (origin/main, origin/HEAD) git-commits: answer the quiz
* bec8d6a journal: add day 1
* 2489574 git-commits: start the module
* 2e21bbd Add my goals
* a2b0751 Say hello
* 2004960 Initial commit
* cc2d0b3 (origin/progress) Update progress
* d92d277 Update progress
```

How to read it, newest at the top:

- Each `*` is a commit, with its short hash and message.
- The lines show parents. Where two lines join into one `*`, that's a merge
  commit: `40856e9` has two parents, `b511c3b` (on main) and `53acf57` (on the
  branch).
- Names in brackets are labels pointing at that commit. `HEAD -> main` means
  you're on `main`, and `add-about` is your branch.
- Below the merge is your history from earlier modules, one straight line.

You'll also see two kinds of label you didn't make. Leave them alone; you
don't need them in this module:

- **`origin/main` and `origin/HEAD`** mark where `main` was the last time you
  pushed: they are GitHub's copy of `main`. (`origin` is Git's name for your
  repo on GitHub. The Remotes and syncing module explains it.) They stay behind
  while you work, and catch up when you `git push` at the end of the module.
- **`Update progress` commits**, labelled `origin/progress`, may show up at the
  very bottom. That's the course's progress card: after you push, GitHub
  Actions checks your work and saves the card on a separate branch called
  `progress`. The graph draws those commits under your first commit, but they
  aren't part of `main`'s history.

Because of `origin/main`, `git switch main` also says something like:

```
Switched to branch 'main'
Your branch is ahead of 'origin/main' by 1 commit.
  (use "git push" to publish your local commits)
```

That's expected. It means `main` has commits that aren't on GitHub yet, and
the number goes up as you work. You don't need to push now: you push once, at
the end of the module.

**A tidier graph.** Swap `--all` for `--branches` to show only the branches in
your Codespace. The `Update progress` commits disappear (`origin/main` still
appears as a label):

```bash
git log --oneline --graph --branches
```

The tasks use `--all`, the one that shows everything, but `--branches` works
for them too.

If you see no names in brackets at all, add `--decorate` to the end of the
command. Press `q` if the output fills the screen: with your earlier modules'
commits underneath, it often will.

## Deleting merged branches

Once a branch is merged, its commits are part of `main`. The label has done its
job, so delete it:

```bash
git branch -d add-about
```

```
Deleted branch add-about (was 53acf57).
```

That deletes only the **label**. The commits stay in `main`'s history. You can
delete several at once: `git branch -d add-contact add-links`.

Two safety nets:

- Git won't delete the branch you're on. Switch to `main` first.
- Git won't delete a branch whose commits aren't merged yet:

  ```
  error: the branch 'add-contact' is not fully merged
  ```

  Deleting it would throw that work away, so `-d` refuses. Merge it first, then
  delete it. (Git's message mentions `git branch -D`, which deletes anyway.
  Don't use it here: that's how work gets lost.)

## Your project

You'll grow a tiny website, one page per branch: **an about page, a contact
page and a links page**, each built on its own branch and merged into `main`.
You'll build it in four tasks. Run the check after every task to get your ✓.

The branches only ever add **different** files, so they never get in each
other's way. (Two branches changing the same lines is called a *conflict*.
That's a later module.)

Start the module:

```bash
uv run course start git-branches
```

You'll get two files in `work/git-branches/`: `index.md` (your site's home
page) and `quiz.yaml`.

**Answer the quiz first.** Open `work/git-branches/quiz.yaml` and answer every
question. The checker only grades your project once the quiz passes, so do this
now. Then check:

```bash
uv run course check git-branches
```

### Task 1: Start a branch

1. **Commit the starter files on main.** Make sure you're on `main`:

   ```bash
   git status
   ```

   The first line should say `On branch main`. (If not, run `git switch main`.)
   Then commit the new files:

   ```bash
   git add work/git-branches
   git commit -m "git-branches: start the module"
   ```

2. **Make a branch and switch to it:**

   ```bash
   git switch -c add-about
   ```

   Git says `Switched to a new branch 'add-about'`. Run `git branch`: the `*` is
   now next to `add-about`.

3. **Create the about page.** Make a new file, `work/git-branches/about.md`
   (in the Codespace: right-click the `git-branches` folder, **New File**, type
   `about.md`, press Enter). Write a heading and a line about yourself, and save:

   ```markdown
   # About me

   I am learning Git, one branch at a time.
   ```

   Or write the whole file from the terminal in one go (`printf` turns each
   `\n` into a new line):

   ```bash
   printf '# About me\n\nI am learning Git, one branch at a time.\n' > work/git-branches/about.md
   ```

4. **Commit it on the branch:**

   ```bash
   git add work/git-branches/about.md
   git commit -m "site: add the about page"
   ```

5. **Look at the graph:**

   ```bash
   git log --oneline --graph --all
   ```

   The top of it looks like this:

   ```
   * 53acf57 (HEAD -> add-about) site: add the about page
   * b511c3b (main) git-branches: start the module
   * d66d5ab (origin/main, origin/HEAD) git-commits: answer the quiz
   ```

   It's still one straight line: `add-about` (where `HEAD` is) is one commit
   ahead of `main`, and `main` hasn't moved. The names in brackets show which
   branch points where. `origin/main` (and any `Update progress` commits at
   the bottom) aren't yours to worry about: see
   [Seeing the branch graph](#seeing-the-branch-graph).

6. **Stay on `add-about` for now** and check:
   `uv run course check git-branches`. Task 1 gets a ✓.

**Taking a break?** The workspace lesson says to push before you stop. But on
a new branch, a plain `git push` fails:

```
fatal: The current branch add-about has no upstream branch.
```

Pushing a branch is the next module's topic, so don't follow Git's suggestion
(`--set-upstream`) yet. Push `main` instead:

```bash
git status            # anything listed? commit it on this branch first
git switch main
git push
```

Your `add-about` branch stays safe in your Codespace. When you come back, run
`git switch add-about` to carry on where you were (Task 2 starts with
`git switch main` anyway). This works at any point in the module.

### Task 2: Merge it back with a merge commit

1. **Check, then switch to main:**

   ```bash
   git status            # "nothing to commit": safe to switch
   git switch main
   ```

   Look in `work/git-branches/`: `about.md` has gone. It's not lost: it's
   committed on `add-about`, and `main` doesn't have it yet.

   Git may also say `Your branch is ahead of 'origin/main' by 1 commit.`
   That's expected: your new commits aren't on GitHub yet, and you push at
   the end.

2. **Merge the branch into main, with a merge commit:**

   ```bash
   git merge --no-ff --no-edit add-about
   ```

   Git prints `Merge made by the 'ort' strategy.` and `about.md` is back.

3. **Look at the graph again:**

   ```bash
   git log --oneline --graph --all
   ```

   You'll see the branch go out and come back in, like the example in
   [Seeing the branch graph](#seeing-the-branch-graph).

4. Check: `uv run course check git-branches`.

**Forgot `--no-ff`?** If Git printed `Fast-forward`, `main` just slid forward
and there's no merge commit. The check explains how to fix it with a couple of
new commits: you don't need to undo anything.

### Task 3: Two features in parallel

Now two pages at once, each on its own branch, both starting from `main`.

1. **The contact page.** From `main`, make a branch, add the page, commit:

   ```bash
   git switch main
   git switch -c add-contact
   ```

   Create `work/git-branches/contact.md`, for example:

   ```markdown
   # Contact

   Find me on GitHub.
   ```

   Save it. (Or from the terminal:
   `printf '# Contact\n\nFind me on GitHub.\n' > work/git-branches/contact.md`.)
   Then:

   ```bash
   git add work/git-branches/contact.md
   git commit -m "site: add the contact page"
   ```

2. **The links page.** Go back to `main` **first**, so the new branch starts
   from `main` and not from `add-contact`:

   ```bash
   git status            # clean? then switch
   git switch main
   git switch -c add-links
   ```

   Create `work/git-branches/links.md`:

   ```markdown
   # Links

   - The Git book: https://git-scm.com/book
   ```

   Save it. (Or from the terminal:
   `printf '# Links\n\n- The Git book: https://git-scm.com/book\n' > work/git-branches/links.md`.)
   Then:

   ```bash
   git add work/git-branches/links.md
   git commit -m "site: add the links page"
   ```

3. **See them side by side:**

   ```bash
   git log --oneline --graph --all
   ```

   Two branches, both starting from your Task 2 merge.

4. **Merge both into main**, one after the other:

   ```bash
   git switch main
   git merge --no-ff --no-edit add-contact
   git merge --no-ff --no-edit add-links
   ```

   `main` has moved since `add-links` started (it now has the contact page), so
   that second merge couldn't be a fast-forward anyway. `--no-ff` does no harm.

5. **Delete the three merged branches**, including `add-about` from Task 2:

   ```bash
   git branch -d add-about add-contact add-links
   git branch
   ```

   Only `main` is left, and your pages are all still in `work/git-branches/`.

6. Check: `uv run course check git-branches`.

### Task 4: Read the branch graph

*Optional.* The module is complete without it.

Find the merge commit that brought the contact page into `main`.

1. Show the graph:

   ```bash
   git log --oneline --graph --all
   ```

2. Find the line for the merge of `add-contact`: a `*` where two lines join,
   with the message `Merge branch 'add-contact'`. With more branches, the
   graph draws extra `|` lines in front of some commits. Here's the top of a
   real graph after Task 3:

   ```
   *   1c085d7 (HEAD -> main) Merge branch 'add-links'
   |\
   | * eec2032 site: add the links page
   * |   2d7349e Merge branch 'add-contact'
   |\ \
   | |/
   |/|
   | * 20648e9 site: add the contact page
   |/
   *   40856e9 Merge branch 'add-about'
   ```

   The line you want is `* |   2d7349e Merge branch 'add-contact'`. Its short
   hash is the 7 letters and digits just before the message (`2d7349e` here).
   (Not the line `site: add the contact page`: that's the commit on the
   branch, before the merge.) Further down you'll also see `origin/main`, and
   maybe some `Update progress` commits: they're not merges, so skip them.

3. Write that hash into a new file, `work/git-branches/graph.txt`, and commit
   it on `main`. Replace `2d7349e` with your hash:

   ```bash
   echo 2d7349e > work/git-branches/graph.txt
   git add work/git-branches/graph.txt
   git commit -m "git-branches: read the graph"
   ```

4. Check: `uv run course check git-branches`.

### Finish: commit and push

Make sure you're on `main`, commit anything left (like quiz answers you changed
later), and push:

```bash
git switch main
git add work/git-branches
git commit -m "git-branches: answer the quiz"
git push
```

If `git commit` says "nothing to commit", everything is committed already: just
run `git push`.

Your branches only ever lived on your computer, and you deleted them after
merging, so there's nothing else to push. `main` holds all their work.

## What you built

![The same great tree later on: amber, teal and coral boughs each loop out from the glowing trunk, carry one small lit cottage, and weave back in so their light runs on inside the trunk, with no signposts left and one explorer looking down from the top, the way your three pages went out on branches and came back into main.](images/what-you-built.webp)

Three pages, like the three cottages on the tree, each made on its own branch
and merged into `main` with a merge commit. The branch names are gone, like the
signposts, but `git log --graph` still shows where each one went out and came
back, because every merge commit remembers both of its parents.

**Something to think about:** if you had let Git fast-forward the first merge,
`about.md` would still be on `main`, but nothing in the history would say it
was ever a branch. A teammate is reading the history six months from now,
looking for when the about page came in and what came in with it. What would
they lose without the merge commit, and is there any time you'd rather they
did?
