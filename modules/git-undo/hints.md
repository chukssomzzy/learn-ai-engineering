# Hints: Undo anything

## I can't find the lost commit

<details><summary>Hint 1</summary>Make sure you're inside the practice repo: <code>cd .scenarios/git-undo</code>. Then run <code>git reflog</code>.</details>
<details><summary>Hint 2</summary>Look for the line that says <code>commit: Add secret sauce</code>. The 7 characters at the start of that line are the commit's hash.</details>

## How do I bring it back?

<details><summary>Hint 1</summary>You want to copy that commit's changes onto <code>main</code> as a new commit. Which command in the lesson does that?</details>
<details><summary>Hint 2</summary><code>git cherry-pick &lt;hash&gt;</code>, using the hash from the reflog.</details>

## "dessert.md is missing"

<details><summary>Hint 1</summary>You probably used <code>git reset --hard</code> to jump back to the sauce commit, which threw the dessert away. Reset the scenario (<code>uv run course start git-undo --reset-scenario</code>) and use cherry-pick instead.</details>

## "answer.bundle not found" or it's out of date

<details><summary>Hint 1</summary>Run <code>git bundle create ../../work/git-undo/answer.bundle main</code> from <strong>inside</strong> <code>.scenarios/git-undo</code>, after you've fixed it. Run it again whenever you change the practice repo.</details>
