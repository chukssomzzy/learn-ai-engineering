# Hints: Your first Python functions

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## greet

<details><summary>Hint 1</summary>An f-string builds text from values: <code>f"Hello, {name}!"</code>. Remember to <code>return</code> it.</details>

## rectangle_area

<details><summary>Hint 1</summary>Area is width times height. Multiplication is <code>*</code>. Don't convert the answer with <code>int()</code>: 2.5 × 3 must stay 7.5.</details>

## is_even

<details><summary>Hint 1</summary>A number is even when dividing it by 2 leaves no remainder. <code>n % 2</code> is the remainder.</details>
<details><summary>Hint 2</summary>Don't list even numbers by hand: it has to work for any number, like 10 or 100. A comparison like <code>n % 2 == 0</code> is already <code>True</code> or <code>False</code>, so you can <code>return</code> it directly. If you use <code>if</code>, make sure the odd case returns <code>False</code> too (with an <code>else</code>).</details>

## initials

<details><summary>Hint 1</summary><code>full_name.split()</code> gives you a list of words.</details>
<details><summary>Hint 2</summary>Start with <code>result = ""</code>. Loop over the words, and for each one add its first letter in capitals (<code>word[0].upper()</code>) and a dot. Return <code>result</code> after the loop.</details>
<details><summary>Hint 3: only the first word counted?</summary>Your <code>return</code> is probably indented inside the loop, so the function stops after one word. Move it back so it lines up with <code>for</code>. See "Return ends the function" in the lesson.</details>

## count_vowels

<details><summary>Hint 1</summary>Make the text all small letters first, so you only have to look for a, e, i, o, u. A string method gives back a NEW string, so store it: <code>text = text.lower()</code>. (A line that only says <code>text.lower()</code> changes nothing.)</details>
<details><summary>Hint 2</summary>Keep a counter at 0. Loop over each letter of the lower-case text; if <code>letter in "aeiou"</code>, add 1. Return the counter after the loop, like <code>count_big</code> in the lesson.</details>

## grade

<details><summary>Hint 1</summary>Start with the line <code>def grade(score):</code>, then indent everything inside it by 4 spaces.</details>
<details><summary>Hint 2</summary>Use <code>if</code> / <code>elif</code> / <code>else</code>, starting with the highest grade: <code>if score &gt;= 90:</code> then <code>elif score &gt;= 80:</code> and so on, with <code>else:</code> returning "F". Highest first matters: Python stops at the first condition that's True, and 95 is also &gt;= 70.</details>

## "gave back None"

<details><summary>Hint 1</summary>For that input, your function reached its end without running a <code>return</code> line. Common causes: an <code>if</code> with no <code>else</code>, a <code>print()</code> where a <code>return</code> should be, or a forgotten <code>return</code> at the end.</details>

## "crashed while loading" or every check fails

<details><summary>Hint 1</summary>Look at the bottom of <code>solution.py</code> for test calls like <code>print(greet("Ada"))</code> and delete them. Use <code>python -i work/python-functions/solution.py</code> to try functions instead.</details>
<details><summary>Hint 2</summary>If the message mentions indentation: every line inside a <code>def</code>, <code>if</code> or <code>for</code> must be indented 4 spaces more than the line that opens it.</details>

## "I can't find a function called ..."

<details><summary>Hint 1</summary>Check the spelling and capitals of your <code>def</code> line. It must match exactly, e.g. <code>def count_vowels(text):</code>.</details>
