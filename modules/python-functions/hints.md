# Hints: Your first Python functions

## greet

<details><summary>Hint 1</summary>An f-string builds text from values: <code>f"Hello, {name}!"</code>.</details>

## rectangle_area

<details><summary>Hint 1</summary>Area is width times height. Multiplication is <code>*</code>.</details>

## is_even

<details><summary>Hint 1</summary>A number is even when dividing it by 2 leaves no remainder.</details>
<details><summary>Hint 2</summary><code>n % 2</code> is the remainder. A comparison like <code>x == 0</code> is already <code>True</code> or <code>False</code>, so you can return it directly.</details>

## initials

<details><summary>Hint 1</summary><code>full_name.split()</code> gives you a list of words.</details>
<details><summary>Hint 2</summary>Start with <code>result = ""</code>. Loop over the words, and for each one add its first letter (<code>word[0]</code>), in capitals, plus a dot.</details>

## count_vowels

<details><summary>Hint 1</summary>Make the text lowercase first, so you only have to look for a, e, i, o, u.</details>
<details><summary>Hint 2</summary>Keep a counter at 0. Loop over each letter; if <code>letter in "aeiou"</code>, add 1. Return the counter.</details>

## "returned None"

<details><summary>Hint 1</summary>Your function prints the answer but doesn't <code>return</code> it. See "Return vs print" in the lesson.</details>
