# Hints: Your first Python functions

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Greet a student

<details><summary>Hint 1</summary>An f-string builds text from values: <code>f"Hello, {name}!"</code>. Remember to <code>return</code> it.</details>
<details><summary>Hint 2: got 'Hello, {name}!'?</summary>The <code>f</code> must go right before the opening quote, with no space: <code>f"Hello, {name}!"</code>. Without it, <code>{name}</code> is just plain text.</details>

## Task 2: Turn a score into a grade

<details><summary>Hint 1</summary>Use <code>if</code> / <code>elif</code> / <code>else</code>, starting with the highest grade: <code>if score &gt;= 90:</code> then <code>elif score &gt;= 80:</code> and so on, with <code>else:</code> returning "F".</details>
<details><summary>Hint 2: grade(95) gives "C"?</summary>Highest first matters: Python stops at the first condition that's True, and 95 is also &gt;= 70. Put <code>score &gt;= 90</code> at the top.</details>
<details><summary>Hint 3: "separate if lines"?</summary>Several <code>if</code> lines in a row are each checked, so when they store the letter (<code>letter = "A"</code>), a later one that's also True overwrites it: 95 is also &gt;= 70. Keep the first <code>if</code> and change every condition after it to <code>elif</code>. Then Python stops at the first one that's True.</details>

## Task 3: Build a student's initials

<details><summary>Hint 1</summary><code>full_name.split()</code> gives you a list of words.</details>
<details><summary>Hint 2</summary>Start with <code>result = ""</code>. Loop over the words, and for each one add its first letter in capitals (<code>word[0].upper()</code>) and a dot. Return <code>result</code> after the loop.</details>
<details><summary>Hint 3: only the first word counted (got "A.")?</summary>Your <code>return</code> is probably indented inside the loop, so the function stops after one word. Move it back so it lines up with <code>for</code>. See "Return ends the function" in the lesson.</details>
<details><summary>Hint 4: only the last word counted (got "L.")?</summary>The loop runs to the end, but each pass throws away the letters from before. Two usual causes: <code>result = ""</code> is indented inside the loop, so it empties <code>result</code> on every word (move it above the <code>for</code>, lined up with it); or you wrote <code>result = word[0].upper() + "."</code>, which replaces <code>result</code> instead of adding to it (write <code>result = result + ...</code>).</details>
<details><summary>Hint 5: small letters instead of capitals?</summary>A string method gives back a NEW string and never changes the original. A line that only says <code>word[0].upper()</code> changes nothing. Use the result straight away: <code>result = result + word[0].upper() + "."</code></details>

## Task 4: Write a report line

<details><summary>Hint 1</summary>You don't need any <code>if</code> or loop here: your <code>initials()</code> and <code>grade()</code> functions already do that work. Call them.</details>
<details><summary>Hint 2</summary>One line is enough: <code>return f"{initials(full_name)} scored {score}: {grade(score)}"</code>. Check the spaces and the colon against the example.</details>
<details><summary>Hint 3: "doesn't call your initials() function"?</summary>Your answer is right, but you repeated the work of an earlier function inside <code>report_line</code>. Delete that copy and call <code>initials(full_name)</code> or <code>grade(score)</code> instead.</details>

## Task 5: Count the passes

<details><summary>Hint 1</summary>Write the def line first, at the very left edge: <code>def count_passes(scores):</code>. Everything inside it is indented by 4 spaces.</details>
<details><summary>Hint 2</summary>It's the <code>count_big</code> pattern from the lesson: <code>count = 0</code>, then <code>for score in scores:</code>, then <code>if score &gt;= 70:</code> add 1 to <code>count</code>. Return <code>count</code> after the loop, lined up with <code>for</code>.</details>
<details><summary>Hint 3: 70 not counted?</summary>70 is a pass. <code>score &gt; 70</code> leaves it out; use <code>score &gt;= 70</code>.</details>
<details><summary>Hint 4: count_passes([80, 80, 80]) gives 1?</summary>Only one score was counted. Two lines must sit outside the loop, lined up with <code>for</code>: <code>count = 0</code> goes <strong>before</strong> it (inside the loop, the count starts again at 0 for every score, so only the last one counts) and <code>return count</code> goes <strong>after</strong> it (inside the loop, the function stops after the first score). If <code>count = 0</code> is inside the loop, <code>count_passes([])</code> also crashes, because the loop never runs and <code>count</code> is never made.</details>

## Task 6 (optional): Find the best score

<details><summary>Hint 1</summary>Start with <code>best = scores[0]</code>. Loop over the scores; whenever one is bigger than <code>best</code>, store it in <code>best</code>. Return <code>best</code> after the loop.</details>
<details><summary>Hint 2: got the lowest score?</summary>You copied <code>lowest()</code> but kept its <code>&lt;</code>. To keep the biggest, use <code>if score &gt; best:</code>.</details>
<details><summary>Hint 3: got the first or the last score?</summary>Check what sits inside the loop. <code>best = scores[0]</code> goes <strong>before</strong> the <code>for</code>: inside, <code>best</code> goes back to the first score on every pass and forgets the 95 it found. <code>return best</code> goes <strong>after</strong> the loop: inside, the function stops after the first score. And only store a score inside an <code>if score &gt; best:</code>, or <code>best</code> just ends up as the last score.</details>

## "gave back None"

<details><summary>Hint 1</summary>For that input, your function reached its end without running a <code>return</code> line. Common causes: an <code>if</code> with no <code>else</code>, a <code>print()</code> where a <code>return</code> should be, or a forgotten <code>return</code> at the end.</details>

## "crashed while loading" or every check fails

<details><summary>Hint 1</summary>Look at the bottom of <code>solution.py</code> for test calls like <code>print(greet("Ada"))</code> and delete them. Use <code>python -i work/python-functions/solution.py</code> to try functions instead.</details>
<details><summary>Hint 2</summary>If the message mentions indentation: every line inside a <code>def</code>, <code>if</code> or <code>for</code> must be indented 4 spaces more than the line that opens it.</details>

## "I can't find a function called ..."

<details><summary>Hint 1</summary>Check the spelling and capitals of your <code>def</code> line. It must match exactly, e.g. <code>def count_passes(scores):</code>.</details>
