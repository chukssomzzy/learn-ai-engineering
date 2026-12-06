# Hints: Rewriting history: rebase

## Task 1: Put your branch on top of main

<details><summary>Hint 1</summary>Make sure you're inside the practice repo: from the course folder, <code>cd .scenarios/git-rebase</code>. <code>pwd</code> should end in <code>.scenarios/git-rebase</code>.</details>
<details><summary>Hint 2</summary>A rebase moves the branch you're <strong>on</strong>. Be on soup (<code>git switch soup</code>), then name the branch to build on: <code>git rebase main</code>.</details>
<details><summary>Hint 3</summary>Then make the bundle from inside the practice repo: <code>git bundle create ../../work/git-rebase/answer.bundle --all</code>, and <code>cd ../..</code> to go back and check.</details>

### "soup has a merge commit"

<details><summary>Hint 1</summary>You ran <code>git merge main</code> (or <code>git pull</code>) on soup. That joins the two lines with a merge commit instead of putting your commits on top.</details>
<details><summary>Hint 2</summary>On soup, run <code>git rebase main</code>. A rebase replays only your own commits and leaves merge commits out, so this straightens it. Then make the bundle again.</details>

### "main has your soup work on it"

<details><summary>Hint 1</summary>You were on main when you rebased or merged, so main moved instead of soup.</details>
<details><summary>Hint 2</summary><code>git switch main</code>, then <code>git reset --hard ORIG_HEAD</code> puts main back to before that command. If you've done more since, <code>git reflog main</code> shows where main has been. Then <code>git switch soup</code> and <code>git rebase main</code>.</details>

## Task 2: Squash the fix-up commits

### How do I edit the todo list?

<details><summary>Hint 1</summary><code>git rebase -i main</code> opens the list in your editor and waits. Run <code>git config core.editor "code --wait"</code> in the practice repo first to get VS Code. Edit, save, and close the tab: the rebase only starts when the tab is closed.</details>
<details><summary>Hint 2</summary>The list is oldest first. "oops" is right below "menu", so change its <code>pick</code> to <code>fixup</code>. Move the "fix typo" line up to just below "Add a tomato soup recipe" (Alt+Up in VS Code), and change its <code>pick</code> to <code>fixup</code>.</details>
<details><summary>Hint 3</summary>Keep the hashes as they are. Only the first word of each line changes, and one line moves:
<pre>
pick ... Add a tomato soup recipe
fixup ... fix typo
pick ... wip
pick ... menu
fixup ... oops
pick ... Add the wifi details
</pre></details>

### "The typo fix ended up in ..." or "too much was squashed"

<details><summary>Hint 1</summary><code>fixup</code> melds a commit into the one just <strong>above</strong> it in the list. A fix-up left where it was ends up in the wrong commit; a <code>fixup</code> on a real commit swallows it.</details>
<details><summary>Hint 2</summary>Undo that rebase and redo it. Right after it: <code>git reset --hard ORIG_HEAD</code>. Later: <code>git reflog soup</code>, find the line from before the mistake, and <code>git reset --hard soup@{N}</code> with its number.</details>

### "The wifi details were squashed into ..." or "has lost the "Add the wifi details" commit"

<details><summary>Hint 1</summary>Only the "fix typo" and "oops" lines change in Task 2. A <code>fixup</code> on the "Add the wifi details" line melds it into the commit above it; deleting that line (or changing it to <code>drop</code>) throws the commit away.</details>
<details><summary>Hint 2</summary>Undo that rebase with <code>git reset --hard ORIG_HEAD</code> (or find the line from before it in <code>git reflog soup</code> and <code>git reset --hard soup@{N}</code>), then redo it with <code>pick</code> on the wifi line.</details>

### A terminal editor opened (Vim or nano)

<details><summary>Hint 1</summary>In Vim (a screen with <code>~</code> on empty lines): press <code>i</code> to type, then <code>Esc</code>, <code>:wq</code> and Enter to save and close. In nano: Ctrl+O, Enter, then Ctrl+X.</details>

## Task 3: Reword unclear messages

<details><summary>Hint 1</summary><code>git rebase -i main</code>, then change <code>pick</code> to <code>reword</code> on the "wip" and "menu" lines only. Save and close.</details>
<details><summary>Hint 2</summary>Git then opens one message at a time. Replace the first line (<code>wip</code>) with <code>Add the cooking steps</code>, save and close the tab. The next one is <code>menu</code>: replace it with <code>Put the soup on the menu</code>, save and close.</details>
<details><summary>Hint 3</summary><code>git log --oneline main..soup</code> shows the result. Spelling counts; capital letters and a final full stop don't.</details>

## Task 4: Rebase through a conflict

### Git says CONFLICT and I'm stuck

<details><summary>Hint 1</summary>That's expected. <code>git status</code> says a rebase is in progress and lists menu.md under "Unmerged paths". Open menu.md.</details>
<details><summary>Hint 2</summary>In a rebase the sides are swapped: the part under <code>&lt;&lt;&lt;&lt;&lt;&lt;&lt; HEAD</code> is main's version (Ada's new toastie price). Your commit is the part above <code>&gt;&gt;&gt;&gt;&gt;&gt;&gt;</code>, the line that names your commit.</details>
<details><summary>Hint 3</summary>You want Ada's <code>- Cheese toastie: 4.20</code> and your <code>- Tomato soup: 3.50</code>. Delete <code>- Cheese toastie: 4.00</code> and the three marker lines. Save, <code>git add menu.md</code>, <code>git rebase --continue</code>, and close the message tab that opens.</details>

### I want to start the rebase over

<details><summary>Hint 1</summary>While Git is stopped at the conflict, <code>git rebase --abort</code> puts everything back as it was. Then <code>git rebase main</code> again.</details>

### "your soup line is gone" or "Ada's new price was undone"

<details><summary>Hint 1</summary>You kept one side only. The soup line gone means you kept main's side (HEAD, "Accept Current Change"): undo that rebase with <code>git reset --hard ORIG_HEAD</code> (or <code>git reflog soup</code>) and redo it.</details>
<details><summary>Hint 2</summary>The toastie back at 4.00 means you kept only your side. Edit menu.md to say <code>- Cheese toastie: 4.20</code>, then <code>git commit -am "Fix the menu after the rebase"</code> and make the bundle again.</details>

### "Your soup line ... should be exactly"

<details><summary>Hint 1</summary>The soup line is there, but its words or price differ from <code>- Tomato soup: 3.50</code>. Capital letters and the bullet (<code>-</code> or <code>*</code>) don't matter.</details>
<details><summary>Hint 2</summary>The rebase is finished, so fix it with a normal commit: edit menu.md, then <code>git commit -am "Fix the menu after the rebase"</code> and make the bundle again.</details>

### "still has conflict marker lines"

<details><summary>Hint 1</summary>The markers were added and the rebase finished, so <code>--continue</code> and <code>--abort</code> won't work now. Fix menu.md, then <code>git commit -am "Fix the menu after the rebase"</code> and make the bundle again.</details>

### "answer.bundle doesn't exist", "doesn't contain the practice repo" or "made before that"

<details><summary>Hint 1</summary>Run <code>pwd</code>. The bundle command only works from <strong>inside</strong> the practice repo, and only after the rebase has finished (<code>git status</code> mustn't say "rebase in progress").</details>
<details><summary>Hint 2</summary><code>git bundle create ../../work/git-rebase/answer.bundle --all</code>. Make it again every time you change the practice repo.</details>

## Task 5 (optional): Move a stray commit to its own branch

<details><summary>Hint 1</summary>Copy first, drop second. <code>git log --oneline main..soup</code> shows the hash of "Add the wifi details".</details>
<details><summary>Hint 2</summary><code>git switch -c wifi main</code> makes the branch from main, and <code>git cherry-pick &lt;hash&gt;</code> copies the commit onto it.</details>
<details><summary>Hint 3</summary>Then <code>git switch soup</code>, <code>git rebase -i main</code>, and change <code>pick</code> to <code>drop</code> on the wifi line. Already dropped it before copying? <code>git reflog</code> still lists it: look for a line ending in "Add the wifi details".</details>
