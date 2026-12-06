# Hints: Undo anything

## Task 1: Find the lost commit

<details><summary>Hint 1</summary>Make sure you're inside the practice repo: from the course folder, <code>cd .scenarios/git-undo</code>. <code>pwd</code> should end in <code>.scenarios/git-undo</code>. Then run <code>git reflog</code>.</details>
<details><summary>Hint 2</summary>Look for the line that says <code>commit: Add secret sauce</code>. The 7 characters at the start of that line are the commit's hash. Not the <code>HEAD@{5}</code> part: the hash before it.</details>
<details><summary>Hint 3</summary>Open <code>work/git-undo/lost.txt</code> in the editor, put only that hash in it, and save. <code>cat ../../work/git-undo/lost.txt</code> (from inside the practice repo) shows what's saved.</details>

## Task 2: Rescue the secret sauce

### How do I bring it back?

<details><summary>Hint 1</summary>You want to copy that commit's changes onto <code>main</code> as a new commit. Which command in the lesson does that?</details>
<details><summary>Hint 2</summary><code>git cherry-pick 9021976</code>, from inside <code>.scenarios/git-undo</code>.</details>

### The check says there's no "Add secret sauce" commit, but the sauce line is there

<details><summary>Hint 1</summary>The check looks for the commit by its message. Cherry-pick keeps the original message; a commit you made by hand has your own message.</details>
<details><summary>Hint 2</summary>If that commit is your newest one, rename it from inside <code>.scenarios/git-undo</code> with <code>git commit --amend -m "Add secret sauce"</code>, then make the bundle again. Otherwise reset the practice repo (<code>uv run course start git-undo --reset-scenario</code>) and use <code>git cherry-pick 9021976</code>.</details>

### "dessert.md is missing"

<details><summary>Hint 1</summary>You probably used <code>git reset --hard</code> to jump back to the sauce commit, which threw the dessert away. From the course folder, reset the practice repo (<code>uv run course start git-undo --reset-scenario</code>) and use cherry-pick instead. Then make the bundle again.</details>

### "answer.bundle doesn't exist", "doesn't contain the practice repo" or "made before that"

<details><summary>Hint 1</summary>Run <code>pwd</code>. The bundle command only works from <strong>inside</strong> the practice repo: the path should end in <code>.scenarios/git-undo</code>. If it doesn't, <code>cd .scenarios/git-undo</code> from the course folder first.</details>
<details><summary>Hint 2</summary>Then run <code>git bundle create ../../work/git-undo/answer.bundle main</code>, and <code>cd ../..</code> to go back. Make the bundle again every time you change the practice repo.</details>

## Task 3 (optional): Rescue the garnish and solve a conflict

### I can't find the garnish commit

<details><summary>Hint 1</summary>It's in <code>git reflog</code> too, on the line that says <code>commit: Add a basil garnish</code>. Deleting a branch doesn't delete its commits.</details>

### Git says CONFLICT and I'm stuck

<details><summary>Hint 1</summary>That's expected. <code>git status</code> shows recipe.md under "Unmerged paths". Open recipe.md: Git put both versions of the last line in it, between marker lines.</details>
<details><summary>Hint 2</summary>You want both new lines: the sauce and the garnish. Delete only the three marker lines (the ones starting with <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt;</code>, <code>=======</code> and <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt;</code>), save, then <code>git add recipe.md</code> and <code>git cherry-pick --continue --no-edit</code>.</details>
<details><summary>Hint 3</summary>Want to start the cherry-pick over? <code>git cherry-pick --abort</code> puts everything back as it was before it. (That only works while Git is still stopped at the conflict.)</details>

### I already finished the cherry-pick and the markers are in the commit

<details><summary>Hint 1</summary>Git says <code>no cherry-pick or revert in progress</code> because the cherry-pick is over, so <code>--continue</code> and <code>--abort</code> won't work. Fix it with a normal commit instead.</details>
<details><summary>Hint 2</summary>Open recipe.md, keep the sauce and the garnish lines, delete the three marker lines and save. Then <code>git commit -am "Remove conflict markers"</code> and make the bundle again. If your newest commit isn't called "Add a basil garnish", run <code>git commit -a --amend -m "Add a basil garnish"</code> instead: it fixes the file and the name in one go.</details>

### A text editor opened in the terminal

<details><summary>Hint 1</summary>You ran <code>git cherry-pick --continue</code> without <code>--no-edit</code>, so Git asks you to confirm the message. In Vim (the screen shows <code>~</code> on empty lines) type <code>:wq</code> and press Enter. In nano, press Ctrl+X.</details>

### "has no basil garnish line yet" but my practice repo has it

<details><summary>Hint 1</summary>Your bundle is older than your fix. From inside <code>.scenarios/git-undo</code>, run <code>git bundle create ../../work/git-undo/answer.bundle main</code> again.</details>
