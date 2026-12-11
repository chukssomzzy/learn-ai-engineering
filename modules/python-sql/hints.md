# Hints: Databases and SQL

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Create the tables

<details><summary>Hint 1</summary>Copy the <code>conn.execute("""CREATE TABLE IF NOT EXISTS books (...)""")</code> from the lesson's <em>Creating a table</em> into <code>create_tables</code>, indented by 4 spaces. Then add a second <code>conn.execute()</code> for <code>members</code>: <code>id INTEGER PRIMARY KEY, name TEXT NOT NULL</code>.</details>
<details><summary>Hint 2: "table books already exists"?</summary>The checks call <code>create_tables()</code> twice. Write <code>CREATE TABLE IF NOT EXISTS</code>, not just <code>CREATE TABLE</code>, for every table.</details>
<details><summary>Hint 3: "got no id: it's NULL"?</summary>Only a column written exactly <code>INTEGER PRIMARY KEY</code> numbers itself in SQLite. <code>INT PRIMARY KEY</code> looks the same, but isn't.</details>
<details><summary>Hint 4: "deleted the rows that were there"?</summary>Take out any <code>DROP TABLE</code>. <code>IF NOT EXISTS</code> already leaves a table that's there alone, with its rows.</details>
<details><summary>Hint 5: "no title was accepted" or "a year may be left empty"?</summary><code>title</code>, <code>author</code> and <code>name</code> are <code>TEXT NOT NULL</code>. <code>year</code> is just <code>INTEGER</code>, with no <code>NOT NULL</code>.</details>
<details><summary>Hint 6: "You can only execute one statement at a time"?</summary>Each <code>conn.execute()</code> runs <strong>one</strong> statement. Don't put both <code>CREATE TABLE</code>s in the same triple-quoted string. Write one <code>conn.execute("""CREATE TABLE IF NOT EXISTS books (...)""")</code>, then a second <code>conn.execute("""CREATE TABLE IF NOT EXISTS members (...)""")</code> under it.</details>

<details><summary>Hint 7: 'near "author": syntax error', or "a missing comma"?</summary>Every column in <code>CREATE TABLE</code> ends with a comma, except the last one. Look at the line the check names, and at the line above it: that one needs a comma at the end. Without it, SQLite reads the next column's name as part of the line above. A column that ends with <code>TEXT</code> or <code>INTEGER</code> and no comma swallows the next column's name, so that column is just missing.</details>
<details><summary>Hint 8: "Check the spelling: books"?</summary>The tables are called <code>books</code> and <code>members</code>, all lower case, and plural. The checks look for exactly those names.</details>

## Task 2: Add and find books

<details><summary>Hint 1: add_book</summary><pre>with conn:
    cur = conn.execute(
        "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
        (title, author, year),
    )
return cur.lastrowid</pre></details>
<details><summary>Hint 2: "a second connection can't see it"?</summary>The row was never committed. Put the <code>INSERT</code> inside a <code>with conn:</code> block (or call <code>conn.commit()</code> after it). Your own connection sees pending changes; nobody else does.</details>
<details><summary>Hint 3: "is part of a value you were given", or "builds its SQL text with an f-string"?</summary>Don't put values into the SQL with an f-string, <code>+</code> or <code>.format()</code>, and don't put quotes around the <code>?</code>s. Write a bare <code>?</code> for each value, and pass the values as a tuple, the second argument of <code>execute()</code>.</details>
<details><summary>Hint 4: "Incorrect number of bindings supplied ... there are 3 supplied"?</summary>One <code>?</code> needs a tuple with one value, and that needs a comma: <code>(name,)</code>. <code>(name)</code> is just the string, so each letter counts as a value.</details>
<details><summary>Hint 5: books_by</summary><pre>rows = conn.execute(
    "SELECT * FROM books WHERE author = ? ORDER BY year", (author,)
).fetchall()
return [dict(row) for row in rows]</pre></details>
<details><summary>Hint 6: "gave back None", "the cursor" or "sqlite3.Row objects"?</summary>"None" means no <code>return</code> line ran: <code>add_book</code> and <code>add_member</code> end with <code>return cur.lastrowid</code>, and <code>books_by</code> with <code>return [dict(row) for row in rows]</code>. <code>fetchall()</code> collects the rows from the cursor, and <code>dict(row)</code> turns each <code>sqlite3.Row</code> into a real dictionary. You need both.</details>

## Task 3: Lend and return books

<details><summary>Hint 1: the loans table</summary><pre>conn.execute("""
    CREATE TABLE IF NOT EXISTS loans (
        id INTEGER PRIMARY KEY,
        book_id INTEGER NOT NULL UNIQUE REFERENCES books (id),
        member_id INTEGER NOT NULL REFERENCES members (id),
        due TEXT NOT NULL
    )
""")</pre></details>
<details><summary>Hint 2: lend</summary>It's <code>add_book</code> again, for <code>loans</code>: <code>INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)</code> with <code>(book_id, member_id, due)</code>, in <code>with conn:</code>, then <code>return cur.lastrowid</code>.</details>
<details><summary>Hint 3: "caught it and hid it"?</summary>Take out the <code>try</code> / <code>except</code> in <code>lend</code>. The <code>IntegrityError</code> is the database saying no: the caller needs to hear it.</details>
<details><summary>Hint 4: give_back</summary><pre>with conn:
    conn.execute("DELETE FROM loans WHERE book_id = ?", (book_id,))</pre>Compare <code>book_id</code>, not <code>id</code>: the loan's own id is a different number.</details>
<details><summary>Hint 5: "should delete the loan, from the loans table"?</summary><code>give_back</code> deletes the <em>loan</em>, not the book: <code>DELETE FROM loans WHERE book_id = ?</code>. The book stays in the library.</details>
<details><summary>Hint 6: "OR IGNORE" in the message?</summary>Write a plain <code>INSERT INTO loans ...</code>. <code>INSERT OR IGNORE</code> tells SQLite to skip a row it doesn't like, without an error, so the caller never hears that the loan didn't happen.</details>
<details><summary>Hint 7: "deleted every loan"?</summary>Your <code>DELETE</code> has no <code>WHERE</code>, so it deletes every row. Add <code>WHERE book_id = ?</code>.</details>

## Task 4: Find overdue loans

<details><summary>Hint 1</summary>It's the three-table <code>JOIN</code> from <em>Joining tables: JOIN</em>, with a <code>WHERE</code>:<pre>rows = conn.execute("""
    SELECT members.name, books.title, loans.due
    FROM loans
    JOIN books ON books.id = loans.book_id
    JOIN members ON members.id = loans.member_id
    WHERE loans.due < ?
    ORDER BY loans.due
""", (today,)).fetchall()</pre>Then give back <code>[dict(row) for row in rows]</code>.</details>
<details><summary>Hint 2: "due today, so it isn't late yet"?</summary>Overdue means due <strong>before</strong> today: <code>&lt;</code>, not <code>&lt;=</code>.</details>
<details><summary>Hint 3: "more rows than loans" or "not a real loan"?</summary>Every <code>JOIN</code> needs an <code>ON</code> that compares a foreign key with the id it points at: <code>books.id = loans.book_id</code> and <code>members.id = loans.member_id</code>.</details>
<details><summary>Hint 4: "The day was read as SQL"?</summary>Put a <code>?</code> where the day goes, with no quotes around it, and pass <code>(today,)</code> as the second argument of <code>execute()</code>. That holds even when the SQL text is kept in a variable first: never <code>.replace()</code>, <code>+</code> or <code>%</code> the day into it.</details>

## Task 5: Count loans per member

<details><summary>Hint 1: the index</summary>In <code>create_tables</code>, after the <code>loans</code> table: <code>conn.execute("CREATE INDEX IF NOT EXISTS loans_by_member ON loans (member_id)")</code>.</details>
<details><summary>Hint 2: loans_per_member</summary><pre>rows = conn.execute("""
    SELECT members.name, COUNT(loans.id) AS on_loan
    FROM members
    LEFT JOIN loans ON loans.member_id = members.id
    GROUP BY members.id
    ORDER BY on_loan DESC, members.name
""").fetchall()</pre>Then give back <code>[dict(row) for row in rows]</code>.</details>
<details><summary>Hint 3: Linus is missing, or has 1 loan?</summary>Missing: use <code>LEFT JOIN</code>, so members with no loans still get a row. One loan: count <code>COUNT(loans.id)</code>, not <code>COUNT(*)</code>, which counts the empty row <code>LEFT JOIN</code> made for him.</details>
<details><summary>Hint 4: "ORDER BY on_loan DESC, members.name"?</summary>Most loans first, then by name: <code>ORDER BY on_loan DESC, members.name</code>. <code>DESC</code> means biggest first. Without it, the rows come back in any order.</details>
<details><summary>Hint 5: the two Adas counted together?</summary><code>GROUP BY members.id</code>, not <code>members.name</code>: two members can share a name.</details>

## Task 6: Lend several books at once

<details><summary>Hint 1</summary><pre>with conn:
    for book_id in book_ids:
        conn.execute(
            "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
            (book_id, member_id, due),
        )</pre></details>
<details><summary>Hint 2: "saved for good"?</summary>Something inside the loop commits: your <code>lend()</code> does, and so does a <code>with conn:</code> inside the loop. Use <strong>one</strong> <code>with conn:</code> around the whole loop, and run the <code>INSERT</code> yourself.</details>
<details><summary>Hint 3: "still pending"?</summary>Without <code>with conn:</code>, nothing undoes the loans made before the error. <code>with conn:</code> rolls them all back when an <code>INSERT</code> fails.</details>
<details><summary>Hint 4: "instead of raising"?</summary>Take out the <code>try</code> / <code>except</code>. <code>with conn:</code> rolls back, then lets the <code>IntegrityError</code> carry on up, which is exactly what the caller needs.</details>
