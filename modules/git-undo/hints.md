# Hints: Undo anything

## I can't find the lost commit

<details><summary>Hint 1</summary>Make sure you're inside the practice repo: <code>cd .scenarios/git-undo</code>. Then run <code>git reflog</code>.</details>
<details><summary>Hint 2</summary>Look for the line that says <code>commit: Add secret sauce</code>. The 7 characters at the start of that line are the commit's hash.</details>

## How do I bring it back?

<details><summary>Hint 1</summary>You want to copy that commit's changes onto <code>main</code> as a new commit. Which command in the lesson does that?</details>
<details><summary>Hint 2</summary><code>git cherry-pick &lt;hash&gt;</code>, using the hash from the reflog.</details>

## "dessert.md is missing"

<details><summary>Hint 1</summary>You probably used <code>git reset --hard</code> to jump back to the sauce commit, which threw the dessert away. From the course folder, reset the practice repo (<code>uv run course start git-undo --reset-scenario</code>) and use cherry-pick instead.</details>

## "answer.bundle doesn't exist", "doesn't contain the practice repo" or "made before that"

<details><summary>Hint 1</summary>Run <code>pwd</code>. The bundle command only works from <strong>inside</strong> the practice repo: the path should end in <code>.scenarios/git-undo</code>. If it doesn't, <code>cd .scenarios/git-undo</code> from the course folder first.</details>
<details><summary>Hint 2</summary>Then run <code>git bundle create ../../work/git-undo/answer.bundle main</code>, and <code>cd ../..</code> to go back. Make the bundle again every time you change the practice repo.</details>
