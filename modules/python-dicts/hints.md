# Hints: Dictionaries and sets

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Count the words

<details><summary>Hint 1</summary>It's <code>count_votes()</code> from "Counting with a dictionary", with <code>text.split()</code> in place of the list of votes. Start with <code>counts = {}</code>, loop over the words, add one to each word's count, and return <code>counts</code> after the loop.</details>
<details><summary>Hint 2: KeyError?</summary><code>counts[word] += 1</code> first reads <code>counts[word]</code>, and a word you haven't seen yet isn't in <code>counts</code>, so there's nothing to read. Use <code>counts[word] = counts.get(word, 0) + 1</code>: <code>.get()</code> gives 0 for a new word.</details>
<details><summary>Hint 3: every count is 1?</summary><code>counts[word] = 1</code> sets the count back to 1 each time the word comes round. Add one to the count so far instead: <code>counts.get(word, 0) + 1</code>.</details>
<details><summary>Hint 4: only the first or the last word counted?</summary>Check what sits inside the loop. <code>counts = {}</code> goes <strong>before</strong> the <code>for</code> (inside, the dictionary is emptied for every word, so only the last one is left). <code>return counts</code> goes <strong>after</strong> the loop, lined up with <code>for</code> (inside, the function stops after the first word).</details>

## Task 2: Ignore case and punctuation

<details><summary>Hint 1</summary>For each word in <code>text.split()</code>: make it lower case with <code>.lower()</code>, strip the punctuation with <code>.strip(".,!?")</code>, and append the result to a new list if it isn't empty. Return the list after the loop.</details>
<details><summary>Hint 2: the words come back unchanged?</summary>String methods give back a <strong>new</strong> string, so a line that only says <code>word.lower()</code> changes nothing. And <code>word = word.lower()</code> inside the loop changes the name <code>word</code>, not the list you're looping over. Build a new list: <code>result = []</code> before the loop, <code>result.append(word.lower().strip(".,!?"))</code> inside it.</details>
<details><summary>Hint 3: the punctuation is still there?</summary>Put the characters to remove inside the brackets: <code>.strip(".,!?")</code>. With nothing in the brackets, <code>.strip()</code> only removes spaces. Strip each <strong>word</strong>, not the whole text: on the whole text it only reaches the very first and last characters.</details>
<details><summary>Hint 4: an empty word '' in the list?</summary>A "word" made only of punctuation, like <code>...</code> or <code>!</code>, is <code>''</code> once it's stripped. Store the cleaned word first, <code>word = word.lower().strip(".,!?")</code>, then append it only if something is left: <code>if word != "":</code> and, indented under it, <code>result.append(word)</code>.</details>
<details><summary>Hint 5: count_words() still counts "The" and "the" separately?</summary>Once <code>clean_words</code> works, change one thing in <code>count_words</code>: loop over <code>clean_words(text)</code> instead of <code>text.split()</code>.</details>

## Task 3: Find the top words

<details><summary>Hint 1</summary>Three steps: <code>counts = count_words(text)</code>, then sort the pairs, then return the first <code>n</code> with <code>[:n]</code>.</details>
<details><summary>Hint 2</summary>Write <code>def get_count(pair): return pair[1]</code> above <code>top_words</code>. Then <code>by_word = sorted(counts.items())</code> and <code>by_count = sorted(by_word, key=get_count, reverse=True)</code>. Return <code>by_count[:n]</code>.</details>
<details><summary>Hint 3: least common first, or sorted by word?</summary>The sort by count needs both <code>key=get_count</code> and <code>reverse=True</code>, and it must be the <strong>last</strong> sort: the last sort decides the final order.</details>
<details><summary>Hint 4: tied words in the wrong order?</summary>Ties keep the order the list was in before the sort by count. Sort by word first, with <code>sorted(counts.items())</code> and <strong>no</strong> <code>reverse</code>, then sort that list by count. If ties come out Z to A, <code>reverse=True</code> is on the word sort too: take it off there.</details>
<details><summary>Hint 5: got a dictionary, words only, None, or an IndexError in get_count?</summary>Return the sorted list of pairs itself: <code>sorted(...)</code> of <code>counts.items()</code> (not of <code>counts</code>, which gives only the words), sliced. If <code>get_count</code> crashes on <code>pair[1]</code> with <code>IndexError: string index out of range</code>, it was handed a word, not a <code>(word, count)</code> pair: you sorted <code>counts</code> instead of <code>counts.items()</code>. Don't turn it back into a dictionary. <code>.sort()</code> gives back <code>None</code>, so use <code>sorted()</code>.</details>

## Task 4: Group words by first letter

<details><summary>Hint 1</summary>Loop over <code>count_words(text)</code>: its keys are the cleaned words, each once. For each word, the letter is <code>word[0]</code>.</details>
<details><summary>Hint 2</summary>Follow <code>group_by_length()</code>: <code>groups = {}</code> before the loop; inside it, <code>if letter not in groups: groups[letter] = []</code>, then <code>groups[letter].append(word)</code>. After the loop, <code>for letter in groups: groups[letter].sort()</code>, then return <code>groups</code>.</details>
<details><summary>Hint 3: KeyError, or got {}?</summary>A new letter has no list yet, so start one before appending: <code>if letter not in groups: groups[letter] = []</code>. <code>groups.get(letter, []).append(word)</code> doesn't work: the new list from <code>.get()</code> is never stored in <code>groups</code>.</details>
<details><summary>Hint 4: only one word per letter?</summary><code>groups[letter] = [word]</code> replaces the list every time. Only create the list when the letter is new, and <code>.append()</code> every word.</details>
<details><summary>Hint 5: a word appears twice, or with capitals?</summary>Loop over <code>count_words(text)</code> rather than <code>text.split()</code>: it cleans the words and has each one only once.</details>
<details><summary>Hint 6: IndexError at word[0]?</summary>An empty word, <code>''</code>, has no first letter. It comes from a "word" that was only punctuation, like <code>!</code>, which is <code>''</code> once stripped. Fix it where the words are cleaned: in <code>clean_words()</code> (Task 2), append a word only if it isn't empty, <code>if word != "":</code>.</details>

## Task 5 (optional): Find the words two texts share

<details><summary>Hint 1</summary>Make a set of each text's cleaned words: <code>set(clean_words(text_a))</code> and the same for <code>text_b</code>.</details>
<details><summary>Hint 2</summary><code>&amp;</code> keeps the items in both sets. Return <code>sorted(set_a &amp; set_b)</code>: <code>sorted()</code> turns the set into a list in alphabetical order.</details>

## Task 6 (optional): Leave out stop words

<details><summary>Hint 1</summary>Follow <code>only_passes()</code>: <code>result = {}</code>, then <code>for word, count in counts.items():</code>, and copy the pair with <code>result[word] = count</code> when <code>word not in stop_words</code>. Return <code>result</code>.</details>
<details><summary>Hint 2: "changed the counts dictionary it was given"?</summary><code>del</code> changes the caller's dictionary, and <code>result = counts</code> is just a second name for that same dictionary. Start from an empty <code>result = {}</code> and only ever add to it.</details>

## "gave back None"

<details><summary>Hint 1</summary>Your function reached its end without running a <code>return</code> line. Check for a <code>print()</code> where a <code>return</code> should be, or a forgotten <code>return</code> at the end, lined up with <code>for</code>.</details>

## "crashed while loading" or every check fails

<details><summary>Hint 1</summary>Look at the bottom of <code>solution.py</code> for test calls like <code>print(count_words("hi"))</code> and delete them. Use <code>python -i work/python-dicts/solution.py</code> to try functions instead.</details>
<details><summary>Hint 2</summary>If the message mentions indentation: every line inside a <code>def</code>, <code>if</code> or <code>for</code> must be indented 4 spaces more than the line that opens it.</details>
