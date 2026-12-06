# Hints: Remotes and syncing

## Task 1: Clone the shared repo and push

### Where do I run the clone?

<details><summary>Hint 1</summary>Inside the practice area. From the course folder: <code>cd .scenarios/git-remotes</code>, then <code>ls</code> should list <code>shared.git</code>, <code>teammate</code> and <code>teammate.py</code>.</details>
<details><summary>Hint 2</summary><code>git clone shared.git me</code> makes a folder called <code>me</code>. Then <code>cd me</code>, and run every other Git command of the project in there. <code>pwd</code> should end in <code>.scenarios/git-remotes/me</code>.</details>

### "fatal: destination path 'me' already exists"

<details><summary>Hint 1</summary>You've cloned it already. Just <code>cd me</code> and carry on.</details>

### "has no commit of yours that adds your name"

<details><summary>Hint 1</summary>Run <code>git status</code> inside <code>me</code>. If it lists <code>team.md</code> as modified, you saved the file but didn't commit: <code>git commit -am "Add me to the team"</code>.</details>
<details><summary>Hint 2</summary>If <code>git log --oneline</code> shows your commit, make the bundle again: it's a snapshot from before your commit.</details>

### "it hasn't been pushed yet"

<details><summary>Hint 1</summary><code>git status</code> says <code>ahead of 'origin/main' by 1 commit</code>: your commit is only in your clone. Run <code>git push</code>, then make the bundle again.</details>

### "answer.bundle doesn't exist", "made from shared.git" or "doesn't contain the team notes repo"

<details><summary>Hint 1</summary>Run <code>pwd</code>. The bundle command only works from <strong>inside your clone</strong>: the path should end in <code>.scenarios/git-remotes/me</code>. From the course folder, <code>cd .scenarios/git-remotes/me</code> first.</details>
<details><summary>Hint 2</summary>Then run <code>git bundle create ../../../work/git-remotes/answer.bundle --all</code> (don't forget <code>--all</code>), and <code>cd ../../..</code> to go back to the course folder.</details>

## Task 2: Get your teammate's work

### "python: command not found"

<details><summary>Hint 1</summary>Use <code>python3 ../teammate.py task2</code> instead.</details>

### "can't open file ... teammate.py"

<details><summary>Hint 1</summary>The script is in the practice area, one folder above your clone. Run it from inside <code>me</code> as <code>python ../teammate.py task2</code>.</details>

### git status says "up to date", but Sam pushed

<details><summary>Hint 1</summary>That's the point of this task. "Up to date" compares with your clone's memory of origin, from the last time it talked to <code>shared.git</code>. Run <code>git fetch</code>, then <code>git status</code> again.</details>

### I fetched, but snacks.md isn't there

<details><summary>Hint 1</summary><code>git fetch</code> only downloads commits and moves <code>origin/main</code>. Your <code>main</code> and your files stay as they were. Run <code>git pull</code> to bring Sam's commit into your <code>main</code>.</details>

### git pull says "You have divergent branches"

<details><summary>Hint 1</summary>You have a commit that isn't pushed yet, and Sam pushed too. <code>git pull --rebase</code> gets his commit and puts yours on top. Then <code>git push</code>.</details>

## Task 3: Push after a rejection

### My push was rejected

<details><summary>Hint 1</summary>That's expected: Sam pushed while you were working, so <code>shared.git</code> has a commit you don't have. Git refuses a push that would throw his commit away.</details>
<details><summary>Hint 2</summary>Get his commit and replay yours on top: <code>git pull --rebase</code>. Then <code>git push</code> again.</details>

### My push wasn't rejected

<details><summary>Hint 1</summary>You probably pushed before running <code>python ../teammate.py task3</code>, so Sam pushed after you and there was nothing to reject. That still counts: run <code>python ../teammate.py task3</code> if you haven't, then <code>git pull</code> to get Sam's schedule, and make the bundle again. Read the lesson's "When a push is rejected" so you know what to do next time.</details>

### "fatal: Need to specify how to reconcile divergent branches"

<details><summary>Hint 1</summary>A plain <code>git pull</code> won't guess whether you want a rebase or a merge. It has fetched, but changed nothing else. Run <code>git pull --rebase</code>.</details>

### A text editor opened in the terminal

<details><summary>Hint 1</summary>Git wants you to confirm a commit message: after a merge pull without <code>--no-edit</code>, or after <code>git rebase --continue</code>. Keep the message as it is. In Vim (the screen shows <code>~</code> on empty lines) type <code>:wq</code> and press Enter. In nano, press Ctrl+X.</details>

### git status says "rebase in progress" or Git says CONFLICT

<details><summary>Hint 1</summary>Sam never edits the files you edit, so this only happens if you changed one of his files too. Open the file Git names, keep the lines you want, delete the marker lines (<code>&lt;&lt;&lt;&lt;&lt;&lt;&lt;</code>, <code>=======</code>, <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt;</code>) and save.</details>
<details><summary>Hint 2</summary><strong>In a rebase the sides are swapped</strong> compared with a merge. The part under <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt; HEAD</code> is <strong>Sam's</strong> version, and the part between <code>=======</code> and <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt;</code> is <strong>yours</strong>: that last line names your commit. For example:
<pre>
&lt;&lt;&lt;&lt;&lt;&lt;&lt; HEAD
- A quiz night on Fridays                 (Sam's line)
=======
- A rota for watering the plant bot       (your line)
&gt;&gt;&gt;&gt;&gt;&gt;&gt; 3a86016 (Add an idea)
</pre>
In VS Code, <strong>Accept Current Change</strong> keeps Sam's and <strong>Accept Incoming Change</strong> keeps yours. To keep both, delete only the three marker lines (or click <strong>Accept Both Changes</strong>).</details>
<details><summary>Hint 3</summary>Then <code>git add &lt;file&gt;</code> and <code>git rebase --continue</code> (if an editor opens, keep the message, save and close it). Or run <code>git rebase --abort</code> to go back to before the pull.</details>

### "cannot pull with rebase: You have unstaged changes"

<details><summary>Hint 1</summary>You have an edit you haven't committed. Commit it first (<code>git commit -am "..."</code>), then run <code>git pull --rebase</code> again.</details>

### "a git push --force replaced main on shared.git"

<details><summary>Hint 1</summary>A force-push made <code>main</code> on <code>shared.git</code> point at your commit, and Sam's schedule fell off the branch. Sam still has it in his own clone, so ask him to push it again: <code>python ../teammate.py task3</code>.</details>
<details><summary>Hint 2</summary>Then <code>git pull</code> to get it back into your clone, check that <code>git log --oneline</code> has both your idea and Sam's schedule, and make the bundle again. Next time a push is rejected, pull first.</details>

## Task 4 (optional): Share a branch

### "The current branch party-plan has no upstream branch"

<details><summary>Hint 1</summary>Expected: a new branch isn't on origin yet, so plain <code>git push</code> doesn't know where to send it. Push it by name the first time: <code>git push -u origin party-plan</code>.</details>

### "fatal: a branch is expected, got remote branch 'origin/party-games'"

<details><summary>Hint 1</summary>Expected: <code>origin/party-games</code> is only your clone's memory of Sam's branch, and you can't commit on it. Switch to the name without <code>origin/</code>: <code>git switch party-games</code>. Git makes your own branch that tracks Sam's. Don't use the <code>--detach</code> option Git suggests.</details>

### "invalid reference: party-games"

<details><summary>Hint 1</summary>Your clone hasn't heard of Sam's branch yet. Run <code>python ../teammate.py task4</code> if you haven't, then <code>git fetch</code>, then <code>git switch party-games</code>.</details>

### "isn't on origin yet" but I pushed

<details><summary>Hint 1</summary>Check the name with <code>git branch -a</code>: it must be exactly <code>party-plan</code>. Then make the bundle again, with <code>--all</code>, so it includes your branches.</details>

### I made the commit on main by mistake

<details><summary>Hint 1</summary>No problem for this task. <code>git switch -c party-plan</code> makes the branch from where you are, so your commit is on it. Push it with <code>git push -u origin party-plan</code>. Your <code>main</code> still has the commit too and is one commit ahead of <code>origin/main</code>: just don't push <code>main</code>.</details>
