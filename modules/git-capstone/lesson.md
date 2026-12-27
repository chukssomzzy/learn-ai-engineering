# Capstone: team workflow

You've learned the pieces one at a time: commits, branches, pull requests,
merge conflicts, remotes. Real work mixes them all, and your teammates don't
wait for you to finish. In this capstone you join a small team and ship three
features with them, in one shared repository, while they push their own work
around you.

![A tiny explorer in a green cloak has rowed up to the dock of the island tree with two new amber lanterns in the boat and looks up to find a fresh teal bough and lantern already at the top of the trunk, while a teammate in a blue cloak rows away with a wave and another in a coral cloak is on their way across, the way teammates push their own work to the shared repository while you are still busy with yours.](images/someone-got-there-first.webp)

There is very little new here. This page is mostly a **briefing** (the team,
its rules, your practice area) and a **recap** of the commands you'll need,
with a pointer to the module each one came from. Near the end you use a trick
from the remotes module for a new job (reviewing a teammate's branch), and
you meet one new thing: tagging a release.

Plan for two to four hours. You don't have to do it in one sitting: everything
stays where you left it.

## The briefing

Sam and Priya run **The Team Cookbook**, a small recipe website. Every page is
a Markdown file:

```
README.md                  what the site is, and the team rules
TEAM.md                    who's on the team
index.md                   the home page: a "## Recipes" list and a "## News" list
recipes/tomato-soup.md     one file per recipe
```

The repository lives on a shared server. You'll clone it, and over four tasks
(and an optional fifth) you'll:

1. join the team,
2. ship a recipe while Sam ships his,
3. list your recipe on the home page while Priya edits the same lines,
4. review and fix a branch Sam pushed in a hurry,
5. (optional) tag the release.

Sam and Priya are played by a script, `team.py`. When a task says so, you run
it, and a teammate pushes their work, exactly as a real one would while you're
busy.

## The team rules

The team's `README.md` lists four rules. They are the whole point of this
capstone:

1. **Every change starts on its own branch**, made from an up-to-date main.
2. **A branch lands on main through a merge commit**, never a fast-forward:
   `git merge --no-ff --no-edit <branch>`, then `git push`.
3. **Never force-push main.**
4. **Keep the recipe list on the home page in alphabetical order.**

Rule 2 is the team's stand-in for a pull request. On GitHub, the **Merge pull
request** button makes a merge commit on main (the pull requests module).
There's no GitHub here, so you make that merge commit yourself and push it.
The result looks the same in history: every feature arrives as a merge commit
with the branch's commits on its side. Sam and Priya follow the same rule.

## Your practice area

```
learn-ai-engineering/              the course folder: run `uv run course ...` here
├── work/git-capstone/             your files: quiz.yaml, answer.bundle
└── .scenarios/git-capstone/       the practice area
    ├── shared.git/                the shared repository (stands in for GitHub)
    ├── team.py                    makes Sam or Priya do their part
    └── me/                        your clone (you make it in Task 1)
```

As in the remotes module: run Git commands inside `me`, run `uv run course ...`
from the course folder, and use `pwd` when you're not sure where you are.

| Command | What it does |
|---|---|
| `cd .scenarios/git-capstone/me` | From the course folder into your clone |
| `cd ../../..` | From `me` back to the course folder |
| `python ../team.py task2` | From inside `me`: runs a teammate's step |

## Recap: ship a feature through a merge commit

From the branches module. One feature, start to finish:

```bash
git switch main
git pull                                 # start from an up-to-date main
git switch -c add-pancakes               # a branch for the feature
# ... edit files ...
git add recipes/pancakes.md
git commit -m "Add the pancakes recipe"
git switch main                          # a merge goes INTO the branch you're on
git merge --no-ff --no-edit add-pancakes
git push
```

- `--no-ff` makes a merge commit even when Git could fast-forward.
- `--no-edit` accepts Git's message, `Merge branch 'add-pancakes'`, without
  opening an editor.

`git log --oneline --graph` shows the shape the team wants: every feature is
a little loop joined back into main by a merge commit.

```
*   5d1c0e2 (HEAD -> main) Merge branch 'add-pancakes'
|\
| * 8a3f4b1 (add-pancakes) Add the pancakes recipe
|/
*   89c8bde Merge branch 'add-priya'
```

### Fixing a missing merge commit

Three slips put your commit on main **without** a merge commit:

- You left out `--no-ff`, and main hadn't moved, so Git did a fast-forward.
- You forgot the branch and committed straight on main.
- You fixed a rejected push with `git pull --rebase` (see "Merge or rebase?"
  below), which copies your commits and leaves merge commits out.

Don't try to rewrite history to fix it: the commit may already be pushed, and
teammates may have it. Fix it **with new commits**. If your branch still has
the original commit (the rebase case), merge it again:

```bash
git switch main
git merge --no-ff --no-edit add-pancakes
git push
```

Otherwise, land a small **follow-up change** the team's way: a new branch, one
more commit for the same feature, and a `--no-ff` merge. (Merging a branch
that main already contains does nothing: Git says `Already up to date.`) The
checker's message suggests the exact change for each task.

## Recap: when your push is rejected

From the remotes module. You push, and Git says:

```
 ! [rejected]        main -> main (fetch first)
error: failed to push some refs to '.../shared.git'
```

A teammate pushed while you were working. Accepting your push would throw
their commits away, so Git refuses. Nothing is broken. Get their work, then
push again:

```bash
git pull --no-rebase --no-edit
git push
```

`git pull --no-rebase` fetches their commits and joins them to yours with a
merge commit, `Merge branch 'main' of .../shared`. Both sides are kept, so
your push now only adds commits, and Git accepts it.

### Merge or rebase?

In the remotes module you used `git pull --rebase`, and that's still a fine
choice **when your unpushed commits are plain commits**: it replays them on
top of your teammate's and keeps history a straight line.

It's the wrong choice here. Because of rule 2, the commit waiting to be pushed
is a **merge commit**, and `git pull --rebase` doesn't keep merge commits: it
copies your branch's commits one at a time onto main and drops the merge. Your
feature would land as if you'd committed it straight on main.

| Your unpushed work on main | Fix a rejected push with |
|---|---|
| Plain commits | `git pull --rebase` (or `--no-rebase`) |
| A merge commit (this team, every time) | `git pull --no-rebase --no-edit` |

Plain `git pull` refuses to choose when both sides have new commits
(`fatal: Need to specify how to reconcile divergent branches`), so when you
have a merge waiting to be pushed, always say which one you want. Plain
`git pull` is fine in the tasks where you have nothing of your own on main
yet: Git just moves main forward.

### Never force-push main

`git push --force` skips the safety check and makes main on the server point
at your commit, whatever was there. Your teammate's commits disappear from
main, and everyone who pulls gets your version without their work. A
rejected push is never a reason to force-push. Pull, then push.

If it happens anyway, don't force-push again to "fix" it. The teammate still
has their work: they push it again, and you pull it.

## Recap: conflicts, and which side is yours

From the merge conflicts module. When both sides changed the same lines, Git
stops the merge and writes both versions into the file:

```
<<<<<<< HEAD
- [Lemonade](recipes/lemonade.md)
=======
- [Pancakes](recipes/pancakes.md)
>>>>>>> list-pancakes
```

- Between `<<<<<<< HEAD` and `=======`: the branch **you're on** (ours).
- Between `=======` and `>>>>>>> ...`: the branch **coming in** (theirs).

"Ours" means the branch you're standing on, not "the lines I wrote". Which
side holds your work depends on what you ran:

| You ran | HEAD (top) is | Incoming (bottom) is |
|---|---|---|
| `git switch main`, `git pull`, then `git merge --no-ff --no-edit list-pancakes` | main, with your teammates' work you just pulled | your branch |
| `git pull --no-rebase` with your own merge already on main | your main | origin/main: your teammates' work |

So read the marker lines: the label after `>>>>>>>` names what's coming in.
(After a `git pull`, the label is a long commit id instead of a name. The
bottom side is still what you pulled.)

To resolve: edit the file until it says what the team wants, delete the three
marker lines, then:

```bash
git add index.md
git commit --no-edit
```

Changed your mind half-way? `git merge --abort` puts everything back as it was
before the merge, as long as you haven't committed yet. `git status` always
tells you whether you're still in the middle of a merge.

## Fixing mistakes with new commits

Once a commit is pushed, teammates may already have it. So in this team,
every repair is a **new** commit, landed the usual way (a branch, a `--no-ff`
merge, a push). Never a rewrite and never a force-push.

| What went wrong | Repair |
|---|---|
| Merge committed with marker lines in a file | New branch, remove the markers and fix the lines, commit, merge, push |
| Conflict resolved wrongly (a line lost, wrong order) | New branch, fix the lines, commit, merge, push |
| Feature on main without a merge commit | See "Fixing a missing merge commit" above |
| Still in the middle of a merge | Finish it (`git add`, `git commit --no-edit`) or `git merge --abort` |

## Reviewing a teammate's branch

You met this in the remotes module ("Working on a teammate's branch"); here
you use it for a review. Sam pushes a branch, `add-smoothie`, and asks you to
review it before it goes on main, like a pull request. First, fetch it:

```bash
git fetch
git branch -a
```

`git branch -a` now lists `remotes/origin/add-smoothie`: your clone's memory
of Sam's branch. Look at what it changes:

```bash
git log --oneline main..origin/add-smoothie   # commits on Sam's branch that main doesn't have
git show origin/add-smoothie                  # the last commit, with its changes
```

To work on it, switch to it by its plain name:

```bash
git switch add-smoothie
```

```
branch 'add-smoothie' set up to track 'origin/add-smoothie'.
Switched to a new branch 'add-smoothie'
```

There was no local `add-smoothie`, so Git made one from `origin/add-smoothie`
and set it to track it (no `-c` needed). Now it's an ordinary branch: commit
your fix on it, and `git push` sends the fix to Sam's branch on the server,
like adding a commit to a pull request. Then merge it into main the usual way.

## Tagging a release

New in this capstone. A **tag** is a name for one commit, such as the version
you released. Unlike a branch, it doesn't move when you commit: it stays on
the commit you gave it.

```bash
git switch main
git tag v1.0                 # tag the commit you're on
git tag                      # list your tags
git push origin v1.0         # send the tag to the server
git ls-remote --tags origin  # list the tags on the server
```

`git push` on its own **doesn't send tags**: push each one by name. Tag only
after everything is merged and pushed, so the tag is on a commit everyone has.
`git log --oneline --decorate` shows `tag: v1.0` next to the commit.

### Tagged the wrong commit?

You can delete a tag and make it again, on the right commit. Switch to the
commit you want (usually `main`, after `git pull`), then:

```bash
git tag -d v1.0        # delete your copy of the tag
git tag v1.0           # make it again, on the commit you're on
```

If you already pushed the old tag, `git push origin v1.0` is refused (the
server's v1.0 is somewhere else). Delete the old one on the server first, then
push the new one:

```bash
git push origin --delete v1.0
git push origin v1.0
```

Do this only while nobody else has the tag. Once teammates may have it,
don't move it: tag the fixed commit with a new name, such as `v1.0.1`.

## Handing in your work: git bundle

As in the remotes module, you hand in your clone as a bundle. From inside `me`:

```bash
git bundle create ../../../work/git-capstone/answer.bundle --all
```

`--all` packs every branch, your remote-tracking branches (`origin/main` and
friends) and your tags, so the checker can see what you merged, what you
pushed and what you tagged. A bundle is a snapshot: after more work, make it
again.

## Your project

**Ship three features with a team.** Start the module from the course folder:

```bash
uv run course start git-capstone
```

This creates your files in `work/git-capstone/` and the practice area in
`.scenarios/git-capstone/`.

**Answer the quiz first**, in `work/git-capstone/quiz.yaml`, then run
`uv run course check git-capstone`. The tasks are only checked once the quiz
passes. The quiz has a question about tags (Task 5), so read "Tagging a
release" even if you skip that task.

Messed up? From the course folder, run
`uv run course start git-capstone --reset-scenario`. It rebuilds the practice
area: `shared.git` goes back to the start and **your clone `me` is deleted**,
so start again from Task 1. Your files in `work/git-capstone/` are kept.

The tasks run the teammates' script with `python`. If your terminal says
`python: command not found`, type `python3` instead.

### Task 1: Join the team

A quick one to warm up: add yourself to `TEAM.md`, the team's way.

1. Clone the shared repository and look around:

   ```bash
   cd .scenarios/git-capstone
   git clone shared.git me
   cd me
   cat README.md
   git log --oneline --graph
   ```

   The log shows Sam's first commit, then Priya joining through a branch and a
   merge commit, `Merge branch 'add-priya'`. You'll do the same.

2. Make a branch, and add a line with your name under Priya's in `TEAM.md`
   (in the editor, or from the terminal with your own name instead of Ada):

   ```bash
   git switch -c join-the-team
   echo "- Ada: new cook" >> TEAM.md
   cat TEAM.md
   git commit -am "Add me to the team"
   ```

3. Merge it into main with a merge commit, and push:

   ```bash
   git switch main
   git merge --no-ff --no-edit join-the-team
   git log --oneline --graph -4
   git push
   ```

   The graph shows your loop: `Merge branch 'join-the-team'` on top, your
   commit on its side.

4. Hand in your clone, go back to the course folder, and check:

   ```bash
   git bundle create ../../../work/git-capstone/answer.bundle --all
   cd ../../..
   uv run course check git-capstone
   ```

   Task 1 should get a ✓.

### Task 2: Ship a feature while a teammate ships theirs

You add a pancakes recipe. Meanwhile, Sam ships his lemonade recipe.

1. Start from an up-to-date main, and make a branch:

   ```bash
   cd .scenarios/git-capstone/me
   git switch main
   git pull
   git switch -c add-pancakes
   ```

2. Create `recipes/pancakes.md` with this content (in Codespaces,
   `code recipes/pancakes.md` opens a new file in the editor):

   ```
   # Pancakes

   Serves 4.

   ## Ingredients

   - 100 g of flour
   - 2 eggs
   - 300 ml of milk

   ## Method

   Whisk everything into a smooth batter, then fry thin pancakes in a hot pan.
   ```

   The first line must be exactly `# Pancakes`. Prefer the terminal? This
   one command writes the same file:

   ```bash
   printf '# Pancakes\n\nServes 4.\n\n## Ingredients\n\n- 100 g of flour\n- 2 eggs\n- 300 ml of milk\n\n## Method\n\nWhisk everything into a smooth batter, then fry thin pancakes in a hot pan.\n' > recipes/pancakes.md
   ```

   Then commit it:

   ```bash
   git add recipes/pancakes.md
   git commit -m "Add the pancakes recipe"
   ```

3. Merge it into main, the team's way:

   ```bash
   git switch main
   git merge --no-ff --no-edit add-pancakes
   ```

4. Meanwhile, Sam ships his lemonade:

   ```bash
   python ../team.py task2
   ```

5. Push yours:

   ```bash
   git push
   ```

   Rejected: `! [rejected]  main -> main (fetch first)`. Sam got there first.
   Don't force-push, and don't use `--rebase` here: it would drop your merge
   commit (see "Merge or rebase?").

6. Get Sam's work with a merge pull, look at the graph, and push again:

   ```bash
   git pull --no-rebase --no-edit
   git log --oneline --graph -8
   git push
   ```

   The graph has both features: your `Merge branch 'add-pancakes'` and Sam's
   `Merge branch 'add-lemonade'`, joined by `Merge branch 'main' of ...`. No
   commit was lost. This time the push works.

7. Make the bundle again and check:

   ```bash
   git bundle create ../../../work/git-capstone/answer.bundle --all
   cd ../../..
   uv run course check git-capstone
   ```

### Task 3: Resolve a real conflict

Now list your pancakes on the home page. Priya is listing Sam's lemonade at
the same time, in the same place.

1. Start a branch from an up-to-date main:

   ```bash
   cd .scenarios/git-capstone/me
   git switch main
   git pull
   git switch -c list-pancakes
   ```

2. In the editor (in Codespaces, `code index.md`), add this line to the
   `## Recipes` list. Rule 4 says alphabetical order, so it goes **above** the
   tomato soup. Don't use `echo >>` for this: it adds a line at the very end
   of the file, under `## News`.

   ```
   - [Pancakes](recipes/pancakes.md)
   ```

   Then commit:

   ```bash
   git commit -am "List the pancakes on the home page"
   ```

3. Meanwhile, Priya lists the lemonade:

   ```bash
   python ../team.py task3
   ```

4. Update main, then merge your branch:

   ```bash
   git switch main
   git pull
   git merge --no-ff --no-edit list-pancakes
   ```

   `CONFLICT (content): Merge conflict in index.md`. You both added a line in
   the same place.

5. Open `index.md`. Which side is yours? You're on main, which now has
   Priya's line, so HEAD (the top) is Priya's lemonade, and the bottom,
   labelled `list-pancakes`, is yours. Both lines belong in the list. Edit it
   so the `## Recipes` list is exactly:

   ```
   - [Lemonade](recipes/lemonade.md)
   - [Pancakes](recipes/pancakes.md)
   - [Tomato soup](recipes/tomato-soup.md)
   ```

   with the three marker lines deleted. Check with `cat index.md`.

6. Finish the merge and push:

   ```bash
   git add index.md
   git commit --no-edit
   git log --oneline --graph -6
   git push
   ```

7. Make the bundle again and check:

   ```bash
   git bundle create ../../../work/git-capstone/answer.bundle --all
   cd ../../..
   uv run course check git-capstone
   ```

### Task 4: Review and fix a teammate's branch

Sam has written a smoothie recipe on a branch and wants a review before it
goes on main.

1. Make Sam push his branch, then fetch it:

   ```bash
   cd .scenarios/git-capstone/me
   python ../team.py task4
   git fetch
   git branch -a
   ```

   `remotes/origin/add-smoothie` is Sam's branch.

2. Review it:

   ```bash
   git log --oneline main..origin/add-smoothie
   git show origin/add-smoothie
   ```

   Read the recipe carefully. Something in the Method is wrong: would you
   really run a blender that long? Work out what it should say.

3. Switch to the branch, fix the mistake, and commit the fix:

   ```bash
   git switch add-smoothie
   ```

   Edit `recipes/smoothie.md` (in Codespaces, `code recipes/smoothie.md`) so
   the Method says to blend for `30 seconds`, save, then:

   ```bash
   git commit -am "Blend the smoothie for 30 seconds"
   git push
   ```

   That `git push` sends your fix to Sam's branch on the server, as if you'd
   added a commit to his pull request.

4. Merge the reviewed branch into main and push:

   ```bash
   git switch main
   git pull
   git merge --no-ff --no-edit add-smoothie
   git log --oneline --graph -5
   git push
   ```

   The graph shows Sam's commit and your fix, one after the other on the
   branch's side, joined into main by your merge commit.

5. Make the bundle again, check, then commit and push your work folder to your
   course repo:

   ```bash
   git bundle create ../../../work/git-capstone/answer.bundle --all
   cd ../../..
   uv run course check git-capstone
   git add work/git-capstone
   git commit -m "git-capstone: ship three features with a team"
   git push
   ```

That completes the capstone and the Git essentials track. Task 5 is optional.

### Task 5: Tag the release

*Optional.* The cookbook is ready for its first release. Tag it.

1. Make sure main is up to date and everything is pushed:

   ```bash
   cd .scenarios/git-capstone/me
   git switch main
   git pull
   git status
   ```

   `git status` should say `Your branch is up to date with 'origin/main'`.

2. Tag it, and push the tag:

   ```bash
   git tag v1.0
   git push origin v1.0
   git ls-remote --tags origin
   git log --oneline --decorate -1
   ```

   The push says `* [new tag]  v1.0 -> v1.0`, and `ls-remote` lists
   `refs/tags/v1.0` on the server.

3. Make the bundle again (`--all` includes tags), check, then commit and push
   your work folder:

   ```bash
   git bundle create ../../../work/git-capstone/answer.bundle --all
   cd ../../..
   uv run course check git-capstone
   git add work/git-capstone
   git commit -m "git-capstone: release v1.0"
   git push
   ```

## What you built

![On a calm evening three small figures in green, blue and coral cloaks share supper at the foot of a great tree whose trunk carries amber, coral and teal boughs, each hung with lanterns and each joined to the trunk at one more lantern, with lemonade, pancakes, a smoothie and tomato soup on the table, a magnifying glass beside them, their boats pulled up on the shore and the island tree glowing across the lake, the way your work and your teammates' each reached main as a branch joined by a merge commit, with nothing lost.](images/what-you-built.webp)

The tree on your shore is `me`, and its trunk is `main`. Every bough is one
change that reached `main` the team's way: a branch, and the lantern where it
meets the trunk is the merge commit that joined it in. Amber is yours, teal
is Sam's and coral is Priya's, and your real `main` has a few more boughs
than the picture. Sam's lemonade landed while your pancakes were still on
their way, and both are in the history, because you took his work in beside
yours instead of pushing over it. The lemonade and the pancakes stand side by
side on the table, the way both lines stayed in the recipe list. The top
bough carries two lanterns, Sam's smoothie and the fix you added when you
reviewed it, which is why a magnifying glass lies on the table. Across the
water, the island tree is `shared.git`, and it holds all of it too. If you
did Task 5, the newest commit on `main` also carries the name `v1.0`, in your
clone and on the server.

**Something to think about:** the four team rules live in a README, and
nothing in `shared.git` enforced them: a force-push would have gone through,
and so would a fast-forward. Sam and Priya never broke a rule, because they
are a script. On a real team of ten people in a hurry, with an AI coding
agent pushing too, which of the four rules would you want the server to
enforce, which can only people keep, and what happens to a rule that is only
written down?
