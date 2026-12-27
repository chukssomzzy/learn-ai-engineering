# Remotes and syncing

So far your commits have lived in one repository on one computer. You've
typed `git push` to send your course work to GitHub, but you haven't had to
think about what it does. That changes when you share a repository with a
teammate: they push too, and your copies drift apart. This module is about
keeping them in sync, and what to do when Git refuses your push.

## What a remote is

A **remote** is another copy of the same repository, somewhere else: on
GitHub, on a server, or just in another folder. Your repository knows it by a
short name. The usual name is **`origin`**: the place you cloned from.

```
               shared repository (GitHub)
              ▲    │                 ▲    │
         push │    │ fetch      push │    │ fetch
              │    ▼                 │    ▼
            your clone            Sam's clone
```

Every clone has the whole history, so you can commit without being online.
Nothing syncs on its own: your clone only talks to the remote when you run
`git fetch`, `git pull` or `git push`.

![A great tree hung with a column of glowing lanterns stands on a bare island across a calm lake, and two twin trees on the near shore each hold their own full column of the same lanterns, while explorers row small boats across the open water carrying copies of lanterns each way, the way every clone has the whole history and commits only travel when someone pushes or fetches.](images/twin-trees.webp)

## Cloning a repository: git clone

`git clone` copies a repository, with its whole history, into a new folder,
and sets up `origin` to point back at where it came from:

```bash
git clone https://github.com/someone/project.git    # from GitHub, into a folder called project
git clone shared.git me                              # from a folder, into a folder called me
```

On GitHub, you get the address from the green **Code** button. In this
module, "GitHub" is a folder called `shared.git`, so everything works offline.
It's a **bare** repository: it has the history but no files to edit, because
nobody works in it directly: people only push to it and fetch from it. That's
what GitHub keeps on its servers too. Bare repositories' names usually end in
`.git`.

## Listing remotes: git remote -v

```bash
git remote -v
```

```
origin	/workspaces/learn-ai-engineering/.scenarios/git-remotes/shared.git (fetch)
origin	/workspaces/learn-ai-engineering/.scenarios/git-remotes/shared.git (push)
```

Each remote's name and address, once for fetching and once for pushing
(they're almost always the same). `-v` means "verbose": plain `git remote`
prints only the names. Run it in your course folder and you'll see a
`github.com` address instead.

## Remote-tracking branches: origin/main

Your clone keeps a note of where each branch was on the remote the last time
the two talked. That note is called a **remote-tracking branch**, and it's named
after the remote: `origin/main`.

```bash
git branch -a
```

```
* main
  remotes/origin/HEAD -> origin/main
  remotes/origin/main
```

`main` is your branch: you commit on it. `origin/main` is your clone's
**memory** of `main` on origin. You never commit on it. Git moves it for you
when you fetch, pull or push.

It doesn't move by itself. If Sam pushes now, your `origin/main` stays where
it was until you next fetch. A branch Sam pushes shows up the same way, as
`origin/<its name>`, once you fetch (see
[Working on a teammate's branch](#working-on-a-teammates-branch)).

## Ahead and behind: git status

`git status` compares your `main` with `origin/main`, and says one of four
things:

| `git status` says | It means | What to do |
|---|---|---|
| `Your branch is up to date with 'origin/main'.` | Same commit | Nothing |
| `Your branch is ahead of 'origin/main' by 1 commit.` | You have a commit origin doesn't | `git push` |
| `Your branch is behind 'origin/main' by 1 commit, and can be fast-forwarded.` | Origin has a commit you don't | `git pull` |
| `Your branch and 'origin/main' have diverged, and have 1 and 1 different commits each, respectively.` | Both | `git pull --rebase`, then `git push` |

Careful: "up to date" means up to date with your clone's *memory* of origin,
from your last fetch. To know what's really on origin right now, run
`git fetch` first.

## Getting new commits: fetch and pull

- **`git fetch`** downloads new commits from origin and moves `origin/main`.
  Your `main` and your files don't change at all. It's always safe.
- **`git pull`** does a `git fetch`, then brings `origin/main` into your
  `main`, so your files change too.

Say Sam pushed commit `D` to origin:

```
before:          A ── B ── C   ◄── main, origin/main         (D is only on origin)

git fetch:       A ── B ── C   ◄── main
                            └── D   ◄── origin/main           ("behind by 1 commit")

git pull:        A ── B ── C ── D   ◄── main, origin/main
```

When you have no new commits of your own, pull simply moves `main` forward to
`origin/main`. That's a **fast-forward**, like the ones you saw when merging
branches: no merge commit, and no conflict possible.

## Sending your commits: git push

**`git push`** uploads the commits your `main` has and origin's doesn't, then
moves `main` on origin to your newest commit. It moves your `origin/main`
too, so `git status` says "up to date" afterwards.

```
before:     A ── B ── C          ◄── origin/main
                       └── Y     ◄── main       ("ahead by 1 commit")
git push:   A ── B ── C ── Y     ◄── main, origin/main
```

Plain `git push` and `git pull` know where to go because, when you clone,
your `main` is set to **track** `origin/main` (Git calls `origin/main` its
**upstream**).

### Pushing a new branch

A branch you create yourself exists only in your clone. It isn't on origin
and doesn't track anything yet, so plain `git push` refuses:

```
fatal: The current branch party-plan has no upstream branch.
To push the current branch and set the remote as upstream, use

    git push --set-upstream origin party-plan
```

Push it by name the first time, with `-u`:

```bash
git switch -c party-plan          # a new branch, as in the branches module
# ... edit, git add, git commit ...
git push -u origin party-plan
```

`git push -u origin party-plan` means "push my `party-plan` branch to
`origin`", and `-u` (short for `--set-upstream`) makes your branch track
`origin/party-plan`. From then on, plain `git push` and `git pull` work on it,
and `git status` tells you if it's ahead or behind.

### Working on a teammate's branch

Now the other way round: Sam pushes a branch called `party-games` and asks
you to add to it. Fetch first, so your clone hears about it, then list the
branches:

```bash
git fetch
git branch -a
```

```
* main
  remotes/origin/HEAD -> origin/main
  remotes/origin/main
  remotes/origin/party-games
```

All you have is `origin/party-games`: your clone's memory of Sam's branch.
You never commit on a remote-tracking branch, so this fails:

```
$ git switch origin/party-games
fatal: a branch is expected, got remote branch 'origin/party-games'
hint: If you want to detach HEAD at the commit, try again with the --detach option.
```

Don't follow that hint: it wouldn't give you a branch to commit on. Use the
name **without** `origin/`:

```
$ git switch party-games
branch 'party-games' set up to track 'origin/party-games'.
Switched to a new branch 'party-games'
```

You had no `party-games` branch, but `origin/party-games` exists, so Git makes
your own `party-games`, starting at Sam's commit, and sets it to track
`origin/party-games`. From then on it works like a branch you pushed yourself:
commit on it, and plain `git push` and `git pull` work. Don't add `-c` here:
`git switch -c party-games` makes a brand-new branch from where you are, with
none of Sam's commits, tracking nothing.

## When a push is rejected

You commit, you push, and Git says no:

```
To /workspaces/learn-ai-engineering/.scenarios/git-remotes/shared.git
 ! [rejected]        main -> main (fetch first)
error: failed to push some refs to '/workspaces/learn-ai-engineering/.scenarios/git-remotes/shared.git'
hint: Updates were rejected because the remote contains work that you do not
hint: have locally. This is usually caused by another repository pushing to
hint: the same ref. If you want to integrate the remote changes, use
hint: 'git pull' before pushing again.
```

(If you've fetched in the meantime, it says `(non-fast-forward)` instead of
`(fetch first)`. Same problem, same fix.)

It means someone pushed while you were working. Here, Sam pushed commit `S`
and you committed `Y`:

```
main on origin:   A ── B ── S
your main:        A ── B ── Y
```

If Git accepted your push, `main` on origin would point at `Y`, and `S`
would no longer be on the branch: Sam's work would be thrown away. A push may
only move a branch **forward**, adding commits on top of what's there (a
fast-forward). Yours wouldn't, so Git refuses. The rejection protects Sam.

Nothing is broken, and your commit is safe. Get Sam's commit, put yours on
top, push again.

(One more rejection looks different. If the message says `protected branch` or
`Repository rule violations`, usually with `Changes must be made through a pull
request`, nobody is allowed to push to that branch at all. Pulling won't fix
that. Push your commits to a new branch and open a pull request instead: see
[How main is guarded at work](../git-pull-requests/lesson.md#how-main-is-guarded-at-work).)

### Fix it: pull, then push

```bash
git pull --rebase
git push
```

`git pull --rebase` fetches Sam's commit, then **replays your commits on top
of his**: it sets your commit aside, moves your `main` to Sam's commit, and
makes your change again on top as a new commit `Y'`:

```
after git pull --rebase:   A ── B ── S ── Y'   ◄── main
```

`Y'` has the same changes and message as `Y`, but a new hash, because its
parent changed. Now your push only adds a commit on top of `S`, so Git accepts
it, and history stays a straight line. That replaying is called **rebasing**;
you'll learn more about it in a later module. For now, "replay my commits on
top of theirs" is all you need.

**Or merge.** You can also join the two with a merge commit, like the merges
you've done before:

```bash
git pull --no-rebase --no-edit
git push
```

`--no-edit` takes Git's suggested merge message instead of opening a text
editor. Both ways keep everyone's work; teams usually pick one. This course
uses `--rebase`.

**Plain `git pull` won't do it.** When both sides have new commits, Git won't
guess which you want:

```
hint: You have divergent branches and need to specify how to reconcile them.
...
fatal: Need to specify how to reconcile divergent branches.
```

It has fetched (so `origin/main` is up to date), but changed nothing else.
Run `git pull --rebase`.

**Pull with nothing uncommitted.** If you have edits you haven't committed,
`git pull --rebase` refuses with `error: cannot pull with rebase: You have
unstaged changes.` Commit your edit first, then pull.

**If the pull hits a conflict** (you and your teammate changed the same
lines), Git stops and marks the clash in the file. Say Sam had also added a
line at the end of `ideas.md` (in this module's project he doesn't: he only
adds new files). `git pull --rebase` says
`CONFLICT (content): Merge conflict in ideas.md`, and the file looks like this
(your hash will differ):

```
# Project ideas

- A bot that waters the office plants
<<<<<<< HEAD
- A quiz night on Fridays
=======
- A rota for watering the plant bot
>>>>>>> 3a86016 (Add an idea)
```

**Careful: in a rebase, the two sides are the other way round from a
merge.** A rebase starts from Sam's commit and replays yours on top, so
`HEAD` is **Sam's** version. Here `- A quiz night on Fridays` is Sam's line,
and `- A rota for watering the plant bot` is yours:

| | During `git pull --rebase` | During a merge (`git pull --no-rebase`) |
|---|---|---|
| Between `<<<<<<< HEAD` and `=======` | **Sam's** version | Your version |
| Between `=======` and `>>>>>>>` | **Your** version (the `>>>>>>>` line names your commit, `(Add an idea)`) | Sam's version |
| VS Code **Accept Current Change** keeps | **Sam's** | Yours |
| VS Code **Accept Incoming Change** keeps | **Yours** | Sam's |

So if you follow the merge habit "HEAD is mine" during a rebase, you throw
away your own change. Read the lines, not the labels: your commit message is
on the `>>>>>>>` line. Usually you want both lines: delete only the three
marker lines (or click **Accept Both Changes**), and save.

Then `git add ideas.md` and `git rebase --continue`. Git may open a text
editor with your commit message: keep it, save and close (in Vim, type `:wq`
and press Enter). After a merge pull, finish with `git commit --no-edit`
instead. Changed your mind? `git rebase --abort` (or `git merge --abort`)
puts you back where you were before the pull.

### Never force-push a shared branch

`git push --force` (or `-f`) skips the safety check. It makes the branch on
origin point at your commit, whatever was there before:

```
main on origin before:          A ── B ── S
git push --force (from Y):      A ── B ── Y        S is gone from main
```

Sam's commit isn't in your history, so it disappears from the shared branch.
Anyone who pulls now gets your version without his work, and Sam finds out
the hard way. **Never force-push a branch other people use**, like `main`. If
your push is rejected, pull first, then push.

## Git on your own computer

*Reading only: nothing to do in this module.* In your Codespace, Git already
knows who you are and is already signed in to GitHub. On a new laptop, say on
your first day at work, you set both up yourself, once.

### Who you are

Every commit records a name and an email. Tell Git yours:

```bash
git config --global user.name "Ada Lovelace"
git config --global user.email "ada@example.com"
```

`--global` means "for every repo on this computer". `git config user.email`
shows what's set now.

GitHub links a commit to your account **by its email**. Use an email that's on
your GitHub account (**Settings**, then **Emails**), or the private `noreply`
address shown on that page. It looks like
`12345678+ada@users.noreply.github.com`. With any other email, your commits show
a plain name that links to nobody, and it's hard to fix later. If you chose
**Keep my email addresses private**, use the `noreply` address.

Some teams also require **signed commits**. A signature proves a commit really
came from you. You set it up once with a key. GitHub's guide *About commit
signature verification* has the steps.

### Signing in to GitHub

The green **Code** button on a repo gives you two kinds of address:

- **HTTPS**: `https://github.com/ada/project.git`
- **SSH**: `git@github.com:ada/project.git`

Either way, GitHub has to know who is pushing. **Your GitHub password doesn't
work for this.** GitHub stopped accepting it for Git in 2021. Pick one way:

**Option 1: HTTPS with the GitHub CLI (the easiest).** Install `gh`, then run:

```bash
gh auth login
```

It asks a few questions. Choose **GitHub.com**, then **HTTPS**, say yes to
authenticating Git with your GitHub credentials, and choose **Login with a web
browser**. After that, `git clone` and `git push` over HTTPS just work.

**Option 2: SSH with a key.** You make a pair of key files: a private one that
stays on your computer, and a public one that you give to GitHub.

```bash
ssh-keygen -t ed25519 -C "ada@example.com"   # press Enter to accept the defaults
cat ~/.ssh/id_ed25519.pub                    # the PUBLIC key: this one is safe to share
```

Copy the line `cat` prints. In GitHub, open **Settings**, then **SSH and GPG
keys**, then **New SSH key**, and paste it. Test it:

```bash
ssh -T git@github.com
```

```
Hi ada! You've successfully authenticated, but GitHub does not provide shell access.
```

**Never share or commit the private key** (the file without `.pub`). It's your
password.

### The two sign-in errors

```
remote: Support for password authentication was removed on August 13, 2021.
...
fatal: Authentication failed for 'https://github.com/ada/project.git/'
```

You used an HTTPS address, and Git asked for a password. Run `gh auth login`,
then push again.

```
git@github.com: Permission denied (publickey).
fatal: Could not read from remote repository.
```

You used an SSH address, but GitHub doesn't know a key from this computer. Add
your public key as in Option 2. Or switch this repo to HTTPS (and use
`gh auth login`):

```bash
git remote -v                                                  # see the address now
git remote set-url origin https://github.com/ada/project.git   # change it
```

`git remote set-url` changes the address a remote points at. Your commits and
branches don't change.

## Handing in your work: git bundle

The checker can't see your practice area: it isn't part of your course repo.
So, as in the merge conflicts module, you hand in your clone as a **bundle**,
one file you can commit. This time, make it with `--all`:

```bash
git bundle create ../../../work/git-remotes/answer.bundle --all
```

`--all` packs every branch **and** your remote-tracking branches
(`origin/main` and friends), so the checker can see both what you committed
and what you pushed. A bundle is a snapshot: if you change your clone
afterwards, make the bundle again.

## Finding your way between folders

This project uses these folders inside your course folder:

```
learn-ai-engineering/              the course folder: run `uv run course ...` here
├── work/git-remotes/              your files: quiz.yaml, answer.bundle
└── .scenarios/git-remotes/        the practice area
    ├── shared.git/                the shared repository (stands in for GitHub)
    ├── teammate/                  Sam's clone
    ├── teammate.py                makes Sam push (you'll run it)
    └── me/                        your clone (you make it in Task 1)
```

| Command | What it does |
|---|---|
| `pwd` | Prints the folder you're in |
| `cd .scenarios/git-remotes/me` | Moves into your clone (from the course folder) |
| `cd ../../..` | Moves up three folders: from `me` back to the course folder (`..` means "the folder above") |
| `ls` | Lists the files in the folder you're in |
| `cat <file>` | Prints a file, e.g. `cat team.md` |

From inside `me`, `../teammate.py` is Sam's script (one folder up), and
`../../../work/git-remotes/` is your work folder (three folders up, then down
into `work`). Git commands act on the repository of the folder you're in, so
run them inside `me`. `uv run course ...` only works from the course folder.

## Your project

You've joined Sam's team. Sam keeps the team's notes in a repository on a
shared server. You'll clone it, push your own work, pull Sam's, and deal with
the moment Git refuses your push. Sam is played by a small script,
`teammate.py`: when you run it, Sam pushes a commit, just as a real teammate
would while you're busy.

Start the module from the course folder:

```bash
uv run course start git-remotes
```

This creates your files in `work/git-remotes/` and the practice area in
`.scenarios/git-remotes/`.

**Answer the quiz first**, in `work/git-remotes/quiz.yaml`, then run
`uv run course check git-remotes`. The tasks are only checked once the quiz
passes. Wrong answers come with a link to the section to re-read.

Messed up? From the course folder, run
`uv run course start git-remotes --reset-scenario`. It rebuilds the whole
practice area: `shared.git` goes back to Sam's first commit and **your clone
`me` is deleted**, so start again from Task 1. Your files in
`work/git-remotes/` are kept.

The tasks run Sam's script with `python`. If your terminal says
`python: command not found`, type `python3` instead.

### Task 1: Clone the shared repo and push

1. Go into the practice area and look around:

   ```bash
   cd .scenarios/git-remotes
   ls
   ```

   You'll see `shared.git`, `teammate` and `teammate.py`.

2. Clone the shared repository into a folder called `me`, and go into it:

   ```bash
   git clone shared.git me
   cd me
   pwd
   ```

   `pwd` should end in `.scenarios/git-remotes/me`. Stay in here for the rest
   of the project.

3. Look at what you got:

   ```bash
   git remote -v
   git log --oneline
   git status
   cat team.md
   ```

   `origin` points at `shared.git`, the history has Sam's first commit, and
   `git status` says you're up to date with `origin/main`.

4. Add your name to the team. Open `team.md` in the editor (in Codespaces,
   `code team.md` opens it), add a line with your name under `- Sam`, like
   `- Ada`, and save. Or do it from the terminal, with your own name instead
   of Ada:

   ```bash
   echo "- Ada" >> team.md
   cat team.md
   ```

   `>>` adds the line to the end of the file. A single `>` would replace the
   whole file, and Sam's lines would be gone, so type two.

5. Commit it, and see what `git status` says now:

   ```bash
   git commit -am "Add me to the team"
   git status
   ```

   The `-a` in `-am` stages every file Git already tracks that you changed,
   so `-am` stages and commits in one go (`-m` is the message, as before). It
   skips brand-new files: use `git add` for those, as in Task 4.

   `Your branch is ahead of 'origin/main' by 1 commit.` Your commit is only in
   your clone so far.

6. Push it to the shared repository:

   ```bash
   git push
   git status
   ```

   The push prints a line like `49a9649..d7a659d  main -> main`, and
   `git status` says you're up to date again.

7. Hand in your clone as a bundle, then go back to the course folder and
   check:

   ```bash
   git bundle create ../../../work/git-remotes/answer.bundle --all
   ls ../../../work/git-remotes
   cd ../../..
   uv run course check git-remotes
   ```

   `ls` lists `answer.bundle`. Task 1 should get a ✓.

### Task 2: Get your teammate's work

Sam has made a snack rota for the Friday meeting. Get it into your clone.

1. Go back into your clone, and make Sam push:

   ```bash
   cd .scenarios/git-remotes/me
   python ../teammate.py task2
   ```

   The script says Sam pushed one commit, `Add the snack rota`.

2. Ask your clone what it knows:

   ```bash
   git status
   ```

   Still `up to date with 'origin/main'`! Your clone hasn't talked to
   `shared.git` since your push, so it doesn't know about Sam's commit.

3. Fetch, and ask again:

   ```bash
   git fetch
   git status
   git log --oneline --all
   ls
   ```

   Now you're `behind 'origin/main' by 1 commit`. The log shows Sam's commit
   with `origin/main` next to it, above yours. But `ls` shows no `snacks.md`
   yet: fetch doesn't touch your files.

4. Pull it into your `main`:

   ```bash
   git pull
   ls
   cat snacks.md
   git log --oneline
   ```

   Git says `Fast-forward`, `snacks.md` is there, and the log has Sam's
   commit on top of yours.

5. Make the bundle again, and check:

   ```bash
   git bundle create ../../../work/git-remotes/answer.bundle --all
   cd ../../..
   uv run course check git-remotes
   ```

### Task 3: Push after a rejection

This time you and Sam both work at the same time.

1. In your clone, add an idea to `ideas.md` (a new line under the plant bot,
   e.g. `- A rota for watering the plant bot`), save, and commit:

   ```bash
   cd .scenarios/git-remotes/me
   echo "- A rota for watering the plant bot" >> ideas.md
   git commit -am "Add an idea"
   ```

2. Meanwhile, Sam pushes a meeting schedule:

   ```bash
   python ../teammate.py task3
   ```

3. Push your idea:

   ```bash
   git push
   ```

   Rejected: `! [rejected]  main -> main (fetch first)`. Read the hint: the
   remote has work you don't have. Don't use `--force`: it would throw away
   Sam's schedule.

4. Get Sam's commit and replay yours on top of it:

   ```bash
   git pull --rebase
   git log --oneline
   git status
   ```

   Git says `Successfully rebased and updated refs/heads/main.` The log is a
   straight line with `Add an idea` on top of `Add the meeting schedule`, and
   you're `ahead of 'origin/main' by 1 commit`.

5. Push again:

   ```bash
   git push
   git status
   ```

   This time it works, and you're up to date.

6. Make the bundle again, check, then commit and push your work folder to
   your course repo:

   ```bash
   git bundle create ../../../work/git-remotes/answer.bundle --all
   cd ../../..
   uv run course check git-remotes
   git add work/git-remotes
   git commit -m "git-remotes: keep up with a teammate"
   git push
   ```

That completes the module. Task 4 is optional.

### Task 4: Share a branch

*Optional.* Start a party plan on its own branch, and share it so Sam can see
it before it goes into `main`. Then do the opposite: pick up a branch Sam
shares with you.

1. In your clone, make a branch and commit a new file on it:

   ```bash
   cd .scenarios/git-remotes/me
   git switch -c party-plan
   echo "# Party plan" > party.md              # > creates the file
   echo "- Friday after the demo" >> party.md  # >> adds a line to its end
   git add party.md
   git commit -m "Start the party plan"
   ```

2. Try a plain push:

   ```bash
   git push
   ```

   `fatal: The current branch party-plan has no upstream branch.` The branch
   isn't on origin yet, and your clone doesn't know where to push it.

3. Push it by name, setting its upstream:

   ```bash
   git push -u origin party-plan
   git status
   git branch -a
   ```

   The push says `* [new branch]  party-plan -> party-plan`. `git status`
   says `up to date with 'origin/party-plan'`, and `git branch -a` lists
   `remotes/origin/party-plan`.

4. Sam starts a branch of his own, for party games. Make him push it, then
   fetch:

   ```bash
   python ../teammate.py task4
   git fetch
   git branch -a
   ```

   `git fetch` prints `* [new branch]  party-games -> origin/party-games`,
   and `git branch -a` lists `remotes/origin/party-games`. You don't have a
   `party-games` branch of your own yet.

5. Switch to Sam's branch. First try it with `origin/`, to see the mistake:

   ```bash
   git switch origin/party-games
   ```

   `fatal: a branch is expected, got remote branch 'origin/party-games'`.
   Now without `origin/`:

   ```bash
   git switch party-games
   git status
   ls
   ```

   Git says `branch 'party-games' set up to track 'origin/party-games'.`,
   `git status` says `up to date with 'origin/party-games'`, and `ls` shows
   Sam's `games.md`. Want to add a game? Append a line to `games.md`, commit
   with `git commit -am "Add a game"`, and plain `git push` sends it to Sam's
   branch, because yours tracks it. (The check looks at `party-plan` only:
   steps 4 and 5 are practice.)

6. Make the bundle again, check, then commit and push your work folder:

   ```bash
   git bundle create ../../../work/git-remotes/answer.bundle --all
   cd ../../..
   uv run course check git-remotes
   git add work/git-remotes
   git commit -m "git-remotes: share a branch"
   git push
   ```

## What you built

![Across a still lake, the bare island tree and your own tree on the near shore hold the same column of glass lanterns, Sam's glowing teal and yours amber, while an explorer rests on the dock beside an empty boat, the way your clone and the shared repository end up holding the same commits once every push and pull is done.](images/what-you-built.webp)

The island tree is `shared.git`, standing in for GitHub, and the tree on your
shore is `me`: a full copy of the history, not a link to it. Its column holds
every commit of the project: Sam's first notes, your name in `team.md`, Sam's
snack rota and meeting schedule, and your idea. Nothing crossed the water by
itself. A lantern only made the trip when you ran a command: `git push` took
yours over, and fetching and pulling brought Sam's back. If Git refused a push
along the way, it was protecting Sam's work, not blocking yours. Now the two
columns match, and `git status` says you're up to date.

**Something to think about:** your clone holds the same history as
`shared.git`, so if `shared.git` were lost tomorrow, you could rebuild it from
`me`. Now picture the real thing: your team's repository on GitHub, and GitHub
down for a day. What could you and Sam still do, what would have to wait, and
what lives on GitHub that isn't in anyone's clone at all?
