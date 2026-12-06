# Hints: Lists and loops in depth

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Find the class average

<details><summary>Hint 1</summary>It's the <code>mean()</code> function from "Adding up: sum, min and max" in the lesson, with <code>scores</code> instead of <code>numbers</code>.</details>
<details><summary>Hint 2</summary>Two lines do it: <code>if len(scores) == 0:</code> then <code>return 0</code> (indented under it), and after that <code>return sum(scores) / len(scores)</code>.</details>
<details><summary>Hint 3: got 87 instead of 87.5?</summary><code>//</code> rounds down to a whole number. Divide with a single <code>/</code>, and don't call <code>round()</code> or <code>int()</code> on the answer.</details>
<details><summary>Hint 4: ZeroDivisionError on an empty list?</summary><code>len([])</code> is 0, and nothing can be divided by 0. Put the empty-list check <strong>before</strong> the division: <code>if len(scores) == 0: return 0</code>.</details>
<details><summary>Hint 5: added up with a loop, and only the first or last score counts?</summary><code>total = 0</code> goes <strong>before</strong> the <code>for</code>, and the <code>return</code> goes <strong>after</strong> it, both lined up with <code>for</code>. Or skip the loop: <code>sum(scores)</code> adds up the whole list for you.</details>

## Task 2: List the students above average

<details><summary>Hint 1</summary>Work out the average once, before the loop: <code>middle = average(scores)</code>. Then it's <code>hot_days()</code> from the lesson, with <code>middle</code> as the limit.</details>
<details><summary>Hint 2</summary><code>result = []</code>, then <code>for name, score in zip(names, scores):</code>, then <code>if score &gt; middle:</code> and <code>result.append(name)</code>. Return <code>result</code> after the loop, lined up with <code>for</code>.</details>
<details><summary>Hint 3: got scores instead of names?</summary>You compare the <strong>score</strong> but keep the <strong>name</strong>: <code>result.append(name)</code>, not <code>result.append(score)</code>.</details>
<details><summary>Hint 4: a student exactly on the average is included?</summary>"Above" means more than. Use <code>&gt;</code>, not <code>&gt;=</code>.</details>
<details><summary>Hint 5: only one name, or none?</summary>The first name only: your <code>return</code> is inside the loop; move it after the loop. The last name only: <code>result = []</code> is inside the loop; move it above the <code>for</code>. No names at all: make sure you call <code>result.append(name)</code> on its own line.</details>
<details><summary>Hint 6: "'NoneType' object has no attribute 'append'"?</summary><code>.append()</code> changes the list and gives back <code>None</code>. Write <code>result.append(name)</code>, not <code>result = result.append(name)</code>.</details>
<details><summary>Hint 7: "not supported between instances of 'int' and 'function'", or UnboundLocalError?</summary>Compare with the average's <strong>answer</strong>, stored in a variable with a different name from the function: <code>middle = average(scores)</code>, then <code>if score &gt; middle:</code>. Writing <code>average = average(scores)</code> or <code>if score &gt; average:</code> both go wrong.</details>
<details><summary>Hint 8: "doesn't call your average()"?</summary>Your answer is right, but you worked the average out again inside <code>above_average</code>. Replace that with a call: <code>middle = average(scores)</code>.</details>

## Task 3: Rank the class

<details><summary>Hint 1</summary>Three steps: build <code>[score, name]</code> pairs, sort them highest first, then take the names back out. Each step has an example in "Lists inside lists".</details>
<details><summary>Hint 2</summary><code>pairs = []</code>; <code>for name, score in zip(names, scores):</code> <code>pairs.append([score, name])</code>. Then <code>in_order = sorted(pairs, reverse=True)</code>, and <code>return [pair[1] for pair in in_order]</code>.</details>
<details><summary>Hint 3: "changed the scores list it was given"?</summary>You called <code>.sort()</code> (or <code>.pop()</code>, <code>.reverse()</code>...) on <code>scores</code> or <code>names</code>, which belong to the caller. Leave them alone: sort your own <code>pairs</code> list with <code>sorted()</code>. See "Changing a list changes it everywhere".</details>
<details><summary>Hint 4: gave back None, or "'NoneType' object is not iterable"?</summary><code>x.sort()</code> gives back <code>None</code>, so <code>in_order = pairs.sort()</code> or <code>return pairs.sort()</code> loses your list. Use <code>in_order = sorted(pairs, reverse=True)</code>.</details>
<details><summary>Hint 5: sorted by name, or lowest first?</summary>Pairs sort by their <strong>first</strong> item, so put the score first: <code>[score, name]</code>, not <code>[name, score]</code>. For highest first, add <code>reverse=True</code>.</details>
<details><summary>Hint 6: "nothing was sorted"?</summary><code>sorted()</code> gives back a NEW list and leaves the old one alone. A line that only says <code>sorted(pairs, reverse=True)</code> does nothing useful: store its answer, <code>in_order = sorted(pairs, reverse=True)</code>, and take the names from <code>in_order</code>.</details>
<details><summary>Hint 7: got the pairs or the scores back, not the names?</summary>After sorting, keep only item 1 of each <code>[score, name]</code> pair: <code>[pair[1] for pair in in_order]</code>.</details>
<details><summary>Hint 8: only one name came back?</summary>The first one only: a <code>return</code> is indented inside a loop; move it after the loop. The last one only: <code>pairs = []</code> is inside the loop; move it above the <code>for</code>.</details>
<details><summary>Hint 9: a student came back twice and another one is missing?</summary>Two students have the same score, and you looked their names up with <code>.index()</code>, e.g. <code>names[scores.index(s)]</code>. <code>.index()</code> always finds the <strong>first</strong> match, so both tied scores give the first student's name. Build <code>[score, name]</code> pairs instead (Hint 2): each name then travels with its own score. Every student must come back exactly once.</details>

## Task 4: Number the top students

<details><summary>Hint 1</summary>Start from your Task 3 answer: <code>ranked(names, scores)[:n]</code> is the top <code>n</code> names.</details>
<details><summary>Hint 2</summary><code>lines = []</code>; <code>for place, name in enumerate(ranked(names, scores)[:n], start=1):</code> <code>lines.append(f"{place}. {name}")</code>. Return <code>lines</code> after the loop.</details>
<details><summary>Hint 3: one student too many, too few, or the wrong ones?</summary><code>[:n]</code> is exactly the first <code>n</code> items: positions 0 to <code>n - 1</code>. Don't add or subtract 1, don't start at 1 (that skips the top student) and don't use <code>[-n:]</code> (that's the bottom of the class).</details>
<details><summary>Hint 4: numbers start at 0?</summary><code>enumerate()</code> counts from 0 unless you give it <code>start=1</code>.</details>
<details><summary>Hint 5: IndexError when n is bigger than the class?</summary>Looping over <code>range(n)</code> and looking up position <code>i</code> crashes when there's no such position. A slice never does: loop over <code>ranked(names, scores)[:n]</code> instead.</details>
<details><summary>Hint 6: "each line needs its place number"?</summary>The names are right, but each line should look like <code>1. Grace</code>. Loop with <code>enumerate(..., start=1)</code> and append <code>f"{place}. {name}"</code>.</details>
<details><summary>Hint 7: only the first or the last line came back?</summary>The first only: <code>return lines</code> is inside the loop; move it after the loop. The last only: <code>lines = []</code> is inside the loop; move it above the <code>for</code>.</details>
<details><summary>Hint 8: "doesn't call your ranked()"?</summary>Your answer is right, but you sorted the class again inside <code>top_n</code>. Replace that with a call: start from <code>ranked(names, scores)</code>.</details>

## Task 5 (optional): Share places when scores tie

<details><summary>Hint 1</summary>Sort <code>[score, name]</code> pairs as in Task 3, but keep the pairs, so you have each score. Before the loop: <code>place = 0</code> and <code>previous = None</code>.</details>
<details><summary>Hint 2</summary>Sorted pairs: <code>sorted_pairs = sorted(pairs, reverse=True)</code>. Before the loop: <code>result = []</code>. In the loop, <code>for position, pair in enumerate(sorted_pairs, start=1):</code>, take <code>score = pair[0]</code> and <code>name = pair[1]</code>. <code>if score != previous: place = position</code>. Then <code>result.append(f"{place}. {name} ({score})")</code>, and finally <code>previous = score</code>. After the loop, <code>return result</code>.</details>
<details><summary>Hint 3: everyone gets a new place (1, 2, 3, 4...)?</summary>A student only gets a new place when their score differs from the one before. Check that <code>previous = None</code> is <strong>above</strong> the loop and that <code>previous = score</code> is the <strong>last</strong> line inside it, so the next round can compare with it.</details>
<details><summary>Hint 4: got 1, 2, 2, 3 instead of 1, 2, 2, 4?</summary>After a tie, the next place is the student's <strong>position</strong> in the list, not one more than the last place: <code>place = position</code>, not <code>place = place + 1</code>.</details>
<details><summary>Hint 5: a tied student gets place 0?</summary><code>place = 0</code> is inside the loop, so it's wiped on every pass. Move it above the <code>for</code>: a tied student then keeps the place of the student before them.</details>
<details><summary>Hint 6: only the first or the last line came back?</summary>The first only: <code>return result</code> is inside the loop; move it after the loop. The last only: <code>result = []</code> is inside the loop; move it above the <code>for</code>.</details>
<details><summary>Hint 7: every line shows the same student?</summary>The first lines inside the loop must be <code>score = pair[0]</code> and <code>name = pair[1]</code>. Without them, <code>name</code> and <code>score</code> still hold the last student from the <code>zip</code> loop that built the pairs.</details>
<details><summary>Hint 8: three tied students got 2, 2, 3?</summary>A tied student keeps the place of the student before them: when the score is the same as <code>previous</code>, don't change <code>place</code> at all. Only a new score gets <code>place = position</code>.</details>

## "gave back None"

<details><summary>Hint 1</summary>For that input, your function reached its end without running a <code>return</code> line. Common causes: a <code>print()</code> where a <code>return</code> should be, a forgotten <code>return</code> at the end, or returning the result of <code>.sort()</code> or <code>.append()</code>, which is always <code>None</code>.</details>

## "crashed while loading" or every check fails

<details><summary>Hint 1</summary>Look at the bottom of <code>solution.py</code> for test calls like <code>print(average(SCORES))</code> and delete them. Use <code>python -i work/python-lists/solution.py</code> to try functions instead.</details>
<details><summary>Hint 2</summary>If the message mentions indentation: every line inside a <code>def</code>, <code>if</code> or <code>for</code> must be indented 4 spaces more than the line that opens it.</details>

## "I can't find a function called ..."

<details><summary>Hint 1</summary>Check the spelling of your <code>def</code> line. It must match exactly, e.g. <code>def above_average(names, scores):</code>.</details>
