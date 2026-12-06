# Hints: Testing with pytest

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Test the price with tax

<details><summary>Hint 1</summary>Below the <code># Task 1</code> line, at the left edge of the file: <code>def test_price_with_tax_adds_20_percent():</code>, then on the next line, indented by 4 spaces, <code>assert price_with_tax(1000) == 1200</code>.</details>
<details><summary>Hint 2: "has no tests yet"?</summary>pytest only runs functions whose names start with <code>test_</code>, written at the very left edge of the file (not indented under something else). Check the name, and that you saved the file.</details>
<details><summary>Hint 3: "fail on a CORRECT shop.py"?</summary>Your test expects a different answer from the one the spec gives. 20% of 1000 is 200, so the price with tax is 1200. Work the number out by hand from the spec, then compare it with your test's <code>==</code> value.</details>
<details><summary>Hint 4: "adds no tax at all"?</summary>None of your tests calls <code>price_with_tax</code>, or the one that does uses a price where tax makes no difference (like 0). Test <code>price_with_tax(1000) == 1200</code>.</details>
<details><summary>Hint 5: pytest shows no dot for test_shop.py?</summary>Run the command from the course folder (the one with <code>curriculum.toml</code>), and name the folder: <code>uv run pytest work/python-testing</code>.</details>
<details><summary>Hint 6: "code outside test functions"?</summary>An <code>assert</code> at the left edge of the file isn't a test: it runs once, while pytest loads the file. When it fails, the whole file fails to load and no test runs, and that doesn't count as catching a bug. Put each <code>assert</code> inside its own <code>def test_...():</code>, indented by 4 spaces. The message names the lines to move.</details>
<details><summary>Hint 7: "pytest skips ..."?</summary>pytest only runs functions whose names start with <code>test_</code>. You wrote the test, but under another name. Rename the function the message names (for example <code>def shipping_works():</code> to <code>def test_shipping_works():</code>), and change nothing else.</details>
<details><summary>Hint 8: "has two functions called"?</summary>Two of your functions share a name, so Python keeps only the last one and the first test never runs. Rename one of them so each name says what its test checks. The message gives both line numbers.</details>

## Task 2: Test the discount and the cart

<details><summary>Hint 1</summary>Three tests, one behaviour each, for example <code>apply_discount(2000, 25) == 1500</code>, <code>cart_total([(250, 4)]) == 1000</code>, and <code>cart_total([(250, 1), (1000, 1)]) == 1250</code>. Give each test its own name that says what it checks.</details>
<details><summary>Hint 2: "gives back the amount taken off"?</summary>At 50% off, the new price and the amount taken off are the same number, so a 50% test can't tell them apart. Use another percent, like 25: 2000 with 25% off is 1500, while the amount taken off is 500.</details>
<details><summary>Hint 3: "ignores the quantity"?</summary>Every item in your cart tests has a quantity of 1, so multiplying by the quantity changes nothing. Add a test with a bigger quantity: <code>cart_total([(250, 4)])</code> is 4 × 250 = 1000.</details>
<details><summary>Hint 4: "only counts the last item"?</summary>Your cart tests only have one item, so "every item" and "the last item" are the same thing. Add a test with two items at different prices: <code>cart_total([(250, 1), (1000, 1)])</code> is 1250.</details>
<details><summary>Hint 5: "has two functions called", or fewer dots than tests?</summary>Two of your tests share a name, often after copying and pasting one. Python keeps only the last function with a name, so the first test never runs, and the check may ask for a test you already wrote. Rename one of them so each name says what its test checks.</details>

## Task 3: Test the edge cases

<details><summary>Hint 1</summary><code>cart_total([]) == 0</code>, <code>apply_discount(2000, 0) == 2000</code>, and <code>apply_discount(2000, 100) == 0</code>: one test each.</details>
<details><summary>Hint 2: "DID NOT RAISE ValueError" on 0% or 100%?</summary>Look at the spec again: the percent can be anything from 0 to 100, both included. So 0% and 100% give back a price and don't raise. Test them with a plain <code>assert ... ==</code>, not <code>pytest.raises</code>: 0% off 2000 is 2000, and 100% off is 0.</details>

## Task 4: Check that bad discounts raise an error

<details><summary>Hint 1</summary>One test each, with the call indented under the <code>with</code> line:<br><code>with pytest.raises(ValueError):</code><br><code>&nbsp;&nbsp;&nbsp;&nbsp;apply_discount(2000, 150)</code><br>and the same with <code>-10</code>.</details>
<details><summary>Hint 2: "name 'pytest' is not defined"?</summary>Put <code>import pytest</code> at the top of the file. The starter file has it: check you didn't delete it.</details>
<details><summary>Hint 3: "raises ValueError there, which is right"?</summary>The call raised, which is what the spec wants, but your test didn't expect it. Don't write <code>assert apply_discount(2000, 150) == ValueError</code>: put the call inside <code>with pytest.raises(ValueError):</code> instead.</details>
<details><summary>Hint 4: "DID NOT RAISE"?</summary>The percent you used is allowed (anything from 0 to 100 is). Use one outside that range, like 150 or -10.</details>

## Task 5: Find and fix the real bug

<details><summary>Hint 1</summary>Three tests: <code>shipping(2000) == 499</code>, <code>shipping(8000) == 0</code>, and <code>shipping(5000) == 0</code>. Run them: one fails on the <code>shop.py</code> you were given.</details>
<details><summary>Hint 2: which one fails, and why?</summary>The order of exactly 5000. The spec says orders of 5000 <b>or more</b> ship free. Read the <code>if</code> in <code>shipping()</code>: does 5000 itself get through it?</details>
<details><summary>Hint 3: the fix</summary><code>total &gt; 5000</code> is only true for orders <b>above</b> 5000. "5000 or more" is <code>total &gt;= 5000</code>. Change that one comparison in <code>shop.py</code>, and nothing else.</details>
<details><summary>Hint 4: "don't reveal its bug yet"?</summary>Your tests all pass on the <code>shop.py</code> you were given, so none of them tests the edge. Add a test for an order of exactly 5000, and work out the expected value from the spec, not from what <code>shipping()</code> gives back.</details>
<details><summary>Hint 5: "put ... back the way it was"?</summary>Only <code>shipping()</code> had a bug. Compare your other functions with the spec in Your project and undo the other changes.</details>
<details><summary>Hint 6: you wrote the 5000 test but the check still asks for it?</summary>Look for two tests with the same name (only the last one runs), a test whose name doesn't start with <code>test_</code> (pytest skips it), or an <code>assert</code> at the left edge of the file instead of inside a <code>def test_...():</code>. The check's message says which.</details>

## Task 6 (optional): Test many prices at once

<details><summary>Hint 1</summary>Directly above the <code>def</code>: <code>@pytest.mark.parametrize("price, expected", [(1000, 1200), (250, 300), (999, 1199)])</code>, then <code>def test_price_with_tax_many(price, expected):</code> with <code>assert price_with_tax(price) == expected</code>.</details>
<details><summary>Hint 2: "rounds to the nearest penny"?</summary>All your prices give a whole number of pence after tax, so rounding never matters. Add 999: 999 × 1.2 is 1198.8, which rounds to 1199.</details>
<details><summary>Hint 3: "didn't make any cases"?</summary>Check the spelling (<code>parametrize</code>, with no "e" between the "t" and the "r"), that the <code>@</code> line is directly above the <code>def</code>, and that the names in the string match the test's arguments.</details>
