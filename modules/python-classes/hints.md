# Hints: Classes and dataclasses

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Describe a book

<details><summary>Hint 1</summary>It's the <code>Film</code> dataclass from the lesson's <em>Dataclasses</em>, with an extra field. At the left edge: <code>@dataclass</code>, then <code>class Book:</code>. Indented under it: <code>title: str</code>, <code>author: str</code>, <code>year: int</code>, <code>available: bool = True</code>.</details>
<details><summary>Hint 2: label()</summary>Under the fields, still indented by 4 spaces: <code>def label(self):</code>, and inside it <code>return f"{self.title} by {self.author} ({self.year})"</code>.</details>
<details><summary>Hint 3: "Book() takes no arguments"?</summary>The <code>@dataclass</code> line is missing, or isn't right above <code>class Book:</code>. Without it, the field lines are only notes, and there's no <code>__init__</code> that takes values.</details>
<details><summary>Hint 4: "takes 0 positional arguments but 1 was given"?</summary>The method needs <code>self</code>: <code>def label(self):</code>. Python passes the book itself in it.</details>
<details><summary>Hint 5: two equal books aren't ==?</summary>You wrote your own <code>__init__</code> instead of using <code>@dataclass</code>. A plain class compares by identity. Delete your <code>__init__</code> and put <code>@dataclass</code> above the class.</details>

## Task 2: Members and a library

<details><summary>Hint 1: Member</summary><code>@dataclass</code>, <code>class Member:</code>, then <code>name: str</code> and <code>loans: list = field(default_factory=list)</code>.</details>
<details><summary>Hint 2: "mutable default ... is not allowed"?</summary>You wrote <code>loans: list = []</code>. That one list would be shared by every member. Write <code>loans: list = field(default_factory=list)</code>, which makes a new list for each member.</details>
<details><summary>Hint 3: Library</summary><code>__init__</code>: <code>self.books = []</code> and <code>self.members = []</code>. <code>add_book</code>: <code>self.books.append(book)</code>. <code>add_member</code>: <code>self.members.append(member)</code>.</details>
<details><summary>Hint 4: libraries share their books?</summary>Make the lists inside <code>__init__</code>, with <code>self.</code> in front. Not <code>books = []</code> straight under <code>class Library:</code> (that's one list for the whole class), and not <code>def __init__(self, books=[]):</code> (that <code>[]</code> is made once and shared).</details>
<details><summary>Hint 5: find_by_author</summary><code>found = []</code>, then <code>for book in self.books:</code>, <code>if book.author == author:</code>, <code>found.append(book)</code>. After the loop, lined up with <code>for</code>: <code>return found</code>.</details>
<details><summary>Hint 6: "name 'books' is not defined"?</summary>Inside a method, the library's own lists are <code>self.books</code> and <code>self.members</code>.</details>

## Task 3: Find a book or a member

<details><summary>Hint 1: LibraryError</summary>At the left edge: <code>class LibraryError(Exception):</code>, then an indented docstring: <code>"""Something the library can't do."""</code>.</details>
<details><summary>Hint 2: find_book</summary><code>for book in self.books:</code>, <code>if book.title == title:</code>, <code>return book</code>. After the loop: <code>raise LibraryError(f"no book called '{title}'")</code>. <code>find_member</code> is the same with <code>self.members</code> and <code>member.name</code>.</details>
<details><summary>Hint 3: it raises even for a book that's there?</summary>The <code>raise</code> is inside the loop (maybe under an <code>else:</code>), so it raises as soon as the first book doesn't match. Move it after the loop, lined up with <code>for</code>.</details>
<details><summary>Hint 4: it never finds anything?</summary>Compare with <code>==</code>, not <code>is</code>. <code>is</code> asks whether two things are the very same object, and two equal texts often aren't.</details>

## Task 4: Lend and return books

<details><summary>Hint 1: Loan</summary><code>@dataclass</code>, <code>class Loan:</code>, then <code>title: str</code> and <code>due: date</code>.</details>
<details><summary>Hint 2: lend</summary><code>book = self.find_book(title)</code>, <code>member = self.find_member(member_name)</code>, then <code>if not book.available: raise LibraryError(f"'{title}' is already on loan")</code>. Only then: <code>loan = Loan(title, today + timedelta(days=LOAN_DAYS))</code>, <code>member.loans.append(loan)</code>, <code>book.available = False</code>, <code>return loan</code>.</details>
<details><summary>Hint 3: "missing 1 required positional argument"?</summary>You called a method on the class, like <code>Library.find_book(title)</code>. Call it on this library: <code>self.find_book(title)</code>.</details>
<details><summary>Hint 4: due 14 days from the real today?</summary>Use the <code>today</code> you were given, not <code>date.today()</code>.</details>
<details><summary>Hint 5: "changed anything" after an error?</summary>Do every check (find the book, find the member, check it's available) before you append the loan or set <code>available</code>.</details>
<details><summary>Hint 6: return_book</summary><code>book = self.find_book(title)</code>. Then <code>for member in self.members:</code> and, inside, <code>for loan in member.loans:</code>. When <code>loan.title == title</code>: <code>member.loans.remove(loan)</code>, <code>book.available = True</code>, <code>return</code>. After both loops: <code>raise LibraryError(f"'{title}' isn't on loan")</code>.</details>
<details><summary>Hint 7: "isn't on loan" error, even though the book was on loan?</summary>Your method found the loan and took it off, but didn't stop. It carried on down to the <code>raise</code> at the bottom. Add a <code>return</code> on its own line right after <code>book.available = True</code>.</details>

## Task 5: Charge overdue fines

<details><summary>Hint 1: fines</summary><code>owed = {}</code>. Loop over <code>self.members</code>, and inside over <code>member.loans</code>. <code>days_late = (today - loan.due).days</code>. <code>if days_late &gt; 0:</code> then <code>owed[member.name] = owed.get(member.name, 0) + days_late * FINE_PER_DAY</code>. After the loops, <code>return owed</code>.</details>
<details><summary>Hint 2: "'&gt;' not supported between instances of 'datetime.timedelta' and 'int'"?</summary>A date minus a date is a timedelta. Its <code>.days</code> is the number: <code>(today - loan.due).days</code>.</details>
<details><summary>Hint 3: only one of Ada's two late books counted?</summary><code>owed[member.name] = fine</code> replaces what was there. Add to it: <code>owed.get(member.name, 0) + fine</code>.</details>
<details><summary>Hint 4: settle</summary><code>member = self.find_member(member_name)</code>, <code>fine = self.fines(today).get(member_name, 0)</code>, then <code>for loan in list(member.loans): self.return_book(loan.title)</code>, then <code>return fine</code>.</details>
<details><summary>Hint 5: a book is left over after settle?</summary><code>return_book</code> removes loans from <code>member.loans</code> while your loop goes over it, so the loop skips some. Loop over a copy: <code>for loan in list(member.loans):</code>.</details>
<details><summary>Hint 6: settle gave back 0?</summary>Work the fine out before returning the books. Once they're back, nothing is late any more.</details>

## Task 6 (optional): Save and load the library

<details><summary>Hint 1: to_dict</summary>Build <code>books</code>, a list of <code>{"title": book.title, "author": book.author, "year": book.year, "available": book.available}</code>, and <code>members</code>, a list of <code>{"name": member.name, "loans": loans}</code>, where each loan is <code>{"title": loan.title, "due": loan.due.isoformat()}</code>. Return <code>{"books": books, "members": members}</code>.</details>
<details><summary>Hint 2: "Object of type date is not JSON serializable"?</summary>Save each due date as text: <code>loan.due.isoformat()</code>.</details>
<details><summary>Hint 3: library_from_dict</summary><code>library = Library()</code>. For each item in <code>data["books"]</code>: <code>library.add_book(Book(item["title"], item["author"], item["year"], item["available"]))</code>. For each item in <code>data["members"]</code>: make a <code>Member(item["name"])</code>, append <code>Loan(loan["title"], date.fromisoformat(loan["due"]))</code> for each saved loan, and add the member. Return <code>library</code>.</details>

## "crashed with ..." or every check fails

<details><summary>Hint 1</summary>Run <code>python -i work/python-classes/solution.py</code>, make the same objects, make the same call, and read the traceback from the bottom up: the last line says what, the <code>File</code> line above it says where in your file. The lesson's <em>Reading an error</em> has the usual ones.</details>
<details><summary>Hint 2</summary>If the file "crashed while loading", look at the bottom of <code>solution.py</code> for test lines like <code>print(Book("Dune", "Frank Herbert", 1965))</code> and delete them. If Python "couldn't read" it, look for a missing <code>:</code> after <code>class</code>, <code>def</code>, <code>if</code> or <code>for</code>, and check the indentation: methods 4 spaces in from <code>class</code>, their bodies 8.</details>
