# Hints: Merge conflicts

## Task 1: Resolve your first conflict

### Git says CONFLICT and I don't know what to do

<details><summary>Hint 1</summary>That's expected: it's the whole point of this task. Run <code>git status</code>: <code>chilli.md</code> is under "Unmerged paths". Open it in the editor and find the line starting with <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt;</code>.</details>
<details><summary>Hint 2</summary>Between <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt; HEAD</code> and <code>=======</code> is main's line (mild). Between <code>=======</code> and <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt; spicy</code> is Bo's line (spicy). Keep one of those two lines and delete everything else in that block, including all three marker lines.</details>
<details><summary>Hint 3</summary>Save, then <code>cat chilli.md</code> and <code>git diff --check</code> to check (it prints nothing when no markers are left), then <code>git add chilli.md</code> and <code>git commit --no-edit</code>.</details>

### "hasn't merged the `spicy` branch yet"

<details><summary>Hint 1</summary>Check where you are with <code>pwd</code> (it should end in <code>.scenarios/git-conflicts</code>) and which branch you're on with <code>git status</code> (it should say <code>On branch main</code>). If not, <code>git switch main</code>.</details>
<details><summary>Hint 2</summary>If <code>git status</code> says "You have unmerged paths" or "you are still merging", the merge isn't finished: fix the file, <code>git add</code> it, then <code>git commit --no-edit</code>. Then make the bundle again.</details>
<details><summary>Hint 3</summary><code>git log --oneline --graph</code> should show <code>Merge branch 'spicy'</code> at the top, with two lines joining into it. If it doesn't, the merge didn't happen: run <code>git merge spicy</code>.</details>

### "still has conflict marker lines"

<details><summary>Hint 1</summary>You committed the file with the <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt;</code>, <code>=======</code> or <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt;</code> lines still in it. Git doesn't check for them: it trusts you.</details>
<details><summary>Hint 2</summary>The merge is over, so <code>git merge --abort</code> won't work. Open the file, delete the marker lines (keep the line you want), save, then <code>git commit -am "Remove conflict markers"</code> and make the bundle again.</details>

### A text editor opened in the terminal

<details><summary>Hint 1</summary>You ran <code>git commit</code> or <code>git merge --continue</code> without <code>--no-edit</code>, so Git asks you to confirm the message. In Vim (the screen shows <code>~</code> on empty lines) press Esc, then type <code>:wq</code> and press Enter. In nano, press Ctrl+X. If a tab opened in VS Code, close it. Next time, use <code>git commit --no-edit</code>.</details>

### "answer.bundle doesn't exist", "doesn't contain the practice repo" or "made before that"

<details><summary>Hint 1</summary>Run <code>pwd</code>. The bundle command only works from <strong>inside</strong> the practice repo: the path should end in <code>.scenarios/git-conflicts</code>. If it doesn't, <code>cd .scenarios/git-conflicts</code> from the course folder first.</details>
<details><summary>Hint 2</summary>Then run <code>git bundle create ../../work/git-conflicts/answer.bundle main</code>, and <code>cd ../..</code> to go back. Make the bundle again every time you change the practice repo.</details>

## Task 2: Keep both changes

<details><summary>Hint 1</summary>This time you don't choose: the recipe wants rice <em>and</em> tortilla chips. Delete only the three marker lines and keep both lines between them. In VS Code, <strong>Accept Both Changes</strong> does exactly that.</details>
<details><summary>Hint 2</summary>The end of chilli.md should be <code>- a spoon of soured cream</code>, <code>- a bowl of rice</code>, <code>- tortilla chips</code>, with no marker lines.</details>

### "lost Bo's line" or "lost Ada's line"

<details><summary>Hint 1</summary>You kept one side, like in Task 1. The merge is already committed, so fix it with a normal commit: add the missing line under the other one in chilli.md, save, then <code>git commit -am "Fix the sides merge"</code> and make the bundle again.</details>

## Task 3: A conflict across two files

<details><summary>Hint 1</summary><code>git status</code> lists both files under "Unmerged paths". Fix them one at a time, and <code>git add</code> each one when it's done. Before each <code>git add</code>, <code>git diff --check &lt;file&gt;</code> lists any marker lines left in that file (it prints nothing when they're all gone).</details>
<details><summary>Hint 2</summary>In <code>chilli.md</code> keep only <code>Serves 12.</code> (Bo's side, "Accept Incoming"). In <code>shopping.md</code> keep both <code>- 2 limes</code> and <code>- 12 paper bowls</code> ("Accept Both"). Delete all the marker lines in both files.</details>
<details><summary>Hint 3</summary>When <code>git status</code> says <code>All conflicts fixed but you are still merging</code>, run <code>git commit --no-edit</code>.</details>

### I aborted and now nothing is merged

<details><summary>Hint 1</summary>That's what <code>git merge --abort</code> does: it puts everything back as before the merge. Run <code>git merge party</code> again to start over.</details>

### "fatal: You have not concluded your merge" or "Merging is not possible because you have unmerged files"

<details><summary>Hint 1</summary>An earlier merge is still in progress. Run <code>git status</code>: either finish it (fix the files, <code>git add</code> them, <code>git commit --no-edit</code>) or back out with <code>git merge --abort</code>. Then try again.</details>

## Task 4 (optional): Combine two edits into one line

<details><summary>Hint 1</summary>Read the two sentences word by word. Ada added "for 5 minutes" after "Fry the onion". Bo added "for 30 minutes" after "simmer". You want both additions in one sentence.</details>
<details><summary>Hint 2</summary>Replace both sentences and the three marker lines with exactly: <code>Fry the onion for 5 minutes. Add the beans, tomatoes and chilli, then simmer for 30 minutes.</code></details>
