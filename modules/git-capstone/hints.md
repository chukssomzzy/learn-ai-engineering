# Hints: Capstone: team workflow

## Everywhere

### "answer.bundle doesn't exist", "has no origin/main in it" or "doesn't contain the team cookbook"

<details><summary>Hint 1</summary>Run <code>pwd</code>. The bundle command only works from <strong>inside your clone</strong>: the path should end in <code>.scenarios/git-capstone/me</code>. From the course folder, <code>cd .scenarios/git-capstone/me</code> first.</details>
<details><summary>Hint 2</summary>Then run <code>git bundle create ../../../work/git-capstone/answer.bundle --all</code> (don't forget <code>--all</code>), and <code>cd ../../..</code> to go back to the course folder.</details>

### "answer.bundle was made before that"

<details><summary>Hint 1</summary>A bundle is a snapshot. Your clone is already right, so just make the bundle again from inside <code>me</code>.</details>

### "python: command not found" or "can't open file ... team.py"

<details><summary>Hint 1</summary>Use <code>python3</code> instead of <code>python</code>. The script is one folder above your clone: run it from inside <code>me</code> as <code>python ../team.py task2</code>.</details>

### team.py says I have to do something first

<details><summary>Hint 1</summary>Each teammate step waits for the one before it, and for your part of the story to be on <code>shared.git</code>. Read its message: it names the step to run, or the task to finish (it usually ends with a successful <code>git push</code>).</details>

### A text editor opened in the terminal

<details><summary>Hint 1</summary>You left out <code>--no-edit</code>, so Git asks you to confirm the merge message. In Vim (the screen shows <code>~</code> on empty lines) press Esc, type <code>:wq</code> and press Enter. In nano, press Ctrl+X.</details>

## Task 1: Join the team

### "Git did a fast-forward" or "made straight on main"

<details><summary>Hint 1</summary>Your name is on main, but not through a merge commit. Don't rewrite history to fix it. The message names a small follow-up change: make it on a new branch, commit, and merge that branch with <code>git merge --no-ff --no-edit &lt;branch&gt;</code>.</details>
<details><summary>Hint 2</summary>Next time, always merge with both options: <code>git merge --no-ff --no-edit join-the-team</code>. Without <code>--no-ff</code>, Git fast-forwards when main hasn't moved.</details>

### "it hasn't been pushed"

<details><summary>Hint 1</summary><code>git status</code> on main says <code>ahead of 'origin/main'</code>: your merge is only in your clone. Run <code>git push</code>, then make the bundle again.</details>

## Task 2: Ship a feature while a teammate ships theirs

### My push was rejected

<details><summary>Hint 1</summary>That's expected: Sam pushed while you were working. Git refuses a push that would throw his commits away.</details>
<details><summary>Hint 2</summary>Run <code>git pull --no-rebase --no-edit</code>, then <code>git push</code>. Not <code>--rebase</code>: it would drop your merge commit.</details>

### "fatal: Need to specify how to reconcile divergent branches"

<details><summary>Hint 1</summary>A plain <code>git pull</code> won't choose between rebase and merge. It has fetched, but changed nothing else. Run <code>git pull --no-rebase --no-edit</code>.</details>

### "fatal: Not possible to fast-forward, aborting"

<details><summary>Hint 1</summary>Your Git is set up to only allow fast-forward pulls (<code>pull.ff = only</code>). Ask for a merge explicitly: <code>git pull --no-rebase --no-ff --no-edit</code>.</details>

### "main has a copy of your commit" or "git pull --rebase"

<details><summary>Hint 1</summary><code>git pull --rebase</code> copied your pancakes commit onto main and left your merge commit out. Your <code>add-pancakes</code> branch still has the original commit, so merge it again: <code>git switch main</code>, <code>git merge --no-ff --no-edit add-pancakes</code>, <code>git push</code>.</details>

### "a git push --force replaced main on shared.git"

<details><summary>Hint 1</summary>Sam's lemonade fell off main on the server. Don't force-push again. Ask Sam to push his work again: <code>python ../team.py task2</code>.</details>
<details><summary>Hint 2</summary>Then <code>git pull --no-rebase --no-edit</code> and <code>git push</code>. Check that <code>git log --oneline --graph</code> has both <code>Merge branch 'add-pancakes'</code> and <code>Merge branch 'add-lemonade'</code>, and make the bundle again.</details>

### My push wasn't rejected

<details><summary>Hint 1</summary>You probably pushed before running <code>python ../team.py task2</code>. That still counts: run it now if you haven't, then <code>git pull --no-rebase --no-edit</code> to get Sam's lemonade, and make the bundle again.</details>

## Task 3: Resolve a real conflict

### I didn't get a conflict

<details><summary>Hint 1</summary>Git only conflicts when both sides change the same place. If you put the pancakes line <em>below</em> the tomato soup, it merged cleanly, but the list isn't alphabetical. Fix the order on a new branch, commit, and merge it with <code>--no-ff</code>.</details>

### Which side is mine?

<details><summary>Hint 1</summary>The top side, after <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt; HEAD</code>, is the branch you're on. The bottom side, up to <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt; list-pancakes</code>, is the branch coming in. If you pulled first and then merged your branch, the bottom side is yours.</details>
<details><summary>Hint 2</summary>Here it doesn't matter much: keep both lines. Delete the three marker lines, and put the list in alphabetical order: Lemonade, Pancakes, Tomato soup.</details>

### "still has conflict marker lines"

<details><summary>Hint 1</summary>The merge was committed with the markers in it, so <code>git merge --abort</code> won't help now. Fix it with a new commit: <code>git switch -c fix-recipe-list</code>, edit index.md, <code>git commit -am "Fix the recipe list"</code>.</details>
<details><summary>Hint 2</summary>Then <code>git switch main</code>, <code>git merge --no-ff --no-edit fix-recipe-list</code>, <code>git push</code>, and make the bundle again.</details>

### "in the middle of a merge"

<details><summary>Hint 1</summary>Run <code>git status</code>. If it lists <code>index.md</code> under "Unmerged paths", fix the file, then <code>git add index.md</code> and <code>git commit --no-edit</code>. To start the merge again from scratch, run <code>git merge --abort</code>.</details>

## Task 4: Review and fix a teammate's branch

### I can't see Sam's branch

<details><summary>Hint 1</summary>Run <code>python ../team.py task4</code> if you haven't, then <code>git fetch</code>. <code>git branch -a</code> should list <code>remotes/origin/add-smoothie</code>.</details>

### What's the mistake?

<details><summary>Hint 1</summary>Read the Method in <code>git show origin/add-smoothie</code>. How long would you run a blender for?</details>
<details><summary>Hint 2</summary>It says to blend for 30 minutes. It should say 30 seconds.</details>

### "fatal: a branch named 'add-smoothie' already exists" or "invalid reference"

<details><summary>Hint 1</summary>If you already have the branch, just <code>git switch add-smoothie</code> (no <code>-c</code>). If Git says the branch doesn't exist, run <code>git fetch</code> first.</details>

### "the fix came after your merge" or "its mistake isn't fixed"

<details><summary>Hint 1</summary>Fixes go on the branch. <code>git switch add-smoothie</code>, make the fix (if it isn't there yet), commit, then <code>git switch main</code> and <code>git merge --no-ff --no-edit add-smoothie</code> again. Git makes a new merge commit that brings the fix in. Push, and bundle again.</details>

## Task 5 (optional): Tag the release

### "shared.git doesn't" have the tag

<details><summary>Hint 1</summary><code>git push</code> doesn't send tags. Push it by name: <code>git push origin v1.0</code>. <code>git ls-remote --tags origin</code> lists the tags on the server.</details>

### "doesn't have everything yet" or "isn't on origin/main"

<details><summary>Hint 1</summary>You tagged too early, or on another branch. A tag doesn't move by itself, so delete it and make it again: <code>git switch main</code>, <code>git pull --no-rebase --no-edit</code>, <code>git tag -d v1.0</code>, <code>git tag v1.0</code>. See "Tagged the wrong commit?" in the lesson.</details>
<details><summary>Hint 2</summary>If you had already pushed the old tag, delete it on the server before you push the new one, or Git refuses: <code>git push origin --delete v1.0</code>, then <code>git push origin v1.0</code>. Make the bundle again.</details>
