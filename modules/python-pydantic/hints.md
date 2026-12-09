# Hints: Type hints and Pydantic

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Describe one order

<details><summary>Hint 1</summary>It's the <code>Ticket</code> model from the lesson's <em>Your first model</em>, with other fields. Under the docstring of <code>class Order(BaseModel):</code>, indented by 4 spaces, one field per line: a name, a colon, a type.</details>
<details><summary>Hint 2: the fields</summary><code>order_id: int</code>, <code>email: str</code>, <code>item: str</code>, <code>quantity: int</code>, <code>ordered_on: date</code>, and last <code>shipped_on: date | None = None</code>. In that order.</details>
<details><summary>Hint 3: "Order has no fields yet"?</summary>The lines under <code>class Order(BaseModel):</code> are still comments (they start with <code>#</code>), or they aren't indented by 4 spaces. Replace the comments with the field lines from Hint 2.</details>
<details><summary>Hint 4: "shipped_on: Field required"?</summary><code>date | None</code> only says None is <em>allowed</em>. A field without a default is still required. Add the default: <code>shipped_on: date | None = None</code>.</details>
<details><summary>Hint 5: "kept quantity as the text '2'" or "holds a whole number in the export"?</summary>That field has the type <code>str</code>. With <code>str</code>, Pydantic keeps text as text, and refuses numbers. Give each field its real type: <code>int</code> for numbers, <code>date</code> for dates.</details>
<details><summary>Hint 6: "takes 1 positional argument but 4 were given"?</summary>A model takes its values by name, never in order: <code>Order(order_id=1001, email="ada@example.com", ...)</code>. For a dictionary, use <code>Order.model_validate(data)</code>.</details>
<details><summary>Hint 7: "Order is a dataclass" or "That rule comes from @dataclass"?</summary>Delete the <code>@dataclass</code> line. A model is <code>class Order(BaseModel):</code>, with <code>BaseModel</code> in the brackets: that's what does the checking.</details>

## Task 2: Reject bad orders with readable reasons

<details><summary>Hint 1: the rules</summary>Change two field lines: <code>item: str = Field(min_length=1)</code> and <code>quantity: int = Field(gt=0)</code>. <code>Field</code> is already imported at the top.</details>
<details><summary>Hint 2: "was accepted, but quantity=-2 is wrong"?</summary>The rule must be in the model, so <code>Order.model_validate(...)</code> itself refuses it. An <code>if</code> in another function doesn't count: the checks make orders straight from the model.</details>
<details><summary>Hint 3: "you can't order 0 books"?</summary>You wrote <code>ge=0</code>: <strong>g</strong>reater than or <strong>e</strong>qual, so 0 gets in. Use <code>gt=0</code>: <strong>g</strong>reater <strong>t</strong>han.</details>
<details><summary>Hint 4: "reasons() has no type hints yet"?</summary>Write the def line as <code>def reasons(error: ValidationError) -&gt; list[str]:</code></details>
<details><summary>Hint 5: reasons</summary><code>found = []</code>, then <code>for problem in error.errors():</code>. Inside: <code>where = ".".join([str(part) for part in problem["loc"]])</code>. If <code>where</code>: <code>found.append(f"{where}: {problem['msg']}")</code>. Otherwise: <code>found.append(problem["msg"])</code>. After the loop, lined up with <code>for</code>: <code>return found</code>.</details>
<details><summary>Hint 6: "loc is a tuple"?</summary>You put <code>problem["loc"]</code> straight into the text, so it shows as <code>('quantity',)</code>. Join it first: <code>".".join([str(part) for part in problem["loc"]])</code> gives <code>quantity</code>.</details>
<details><summary>Hint 7: "When loc is empty"?</summary>For broken JSON, <code>loc</code> is <code>()</code>, so <code>where</code> is <code>""</code> and your text starts with <code>": "</code>. Check <code>if where:</code> first, and otherwise append just <code>problem["msg"]</code>.</details>
<details><summary>Hint 8: "gave back only 1 of the 4 problems"?</summary>The <code>return found</code> is inside the loop, so it returns after the first problem. Move it out: line it up with <code>for</code>.</details>
<details><summary>Hint 9: "object is not iterable"?</summary><code>errors</code> is a method: call it, <code>error.errors()</code>, with brackets.</details>

## Task 3: Check the whole export

<details><summary>Hint 1: the shape</summary>Type hints: <code>def load_orders(path: Path) -&gt; tuple[list[Order], list[str]]:</code>. Then <code>orders = []</code>, <code>report = []</code>, <code>lines = path.read_text(encoding="utf-8").splitlines()</code>, a loop, and at the end <code>return orders, report</code>.</details>
<details><summary>Hint 2: the loop</summary><code>for number, line in enumerate(lines, start=1):</code>. First inside it: <code>if line.strip() == "":</code> then <code>continue</code>.</details>
<details><summary>Hint 3: one line</summary>Still inside the loop: <code>try:</code> and, indented under it, <code>orders.append(Order.model_validate_json(line))</code>. Then <code>except ValidationError as err:</code> and, under it, <code>for reason in reasons(err):</code> with <code>report.append(f"line {number}: {reason}")</code>.</details>
<details><summary>Hint 4: "stopped after the first bad line" or "stopped with a ValidationError"?</summary>Your <code>try</code> is around the whole loop, or missing. It must be <em>inside</em> the loop, around the one line that makes the <code>Order</code>, so each line gets its own try.</details>
<details><summary>Hint 5: "numbered the lines from 0"?</summary><code>enumerate(lines)</code> counts from 0. People count from 1: <code>enumerate(lines, start=1)</code>.</details>
<details><summary>Hint 6: "wrong line numbers after the blank line"?</summary>You count only the lines you validate. A blank line is still a line of the file. Let <code>enumerate</code> count every line, and <code>continue</code> past the blank ones.</details>
<details><summary>Hint 7: "reported the blank lines as broken JSON"?</summary>Skip them: <code>if line.strip() == "":</code> then <code>continue</code>, at the top of the loop.</details>
<details><summary>Hint 8: "json.loads() crashed on a line that isn't valid JSON"?</summary>Don't use <code>json.loads</code>. <code>Order.model_validate_json(line)</code> reads the JSON and checks it in one step, and broken JSON becomes a <code>ValidationError</code> like every other problem. If you catch <code>json.JSONDecodeError</code> yourself instead, your report's "Invalid JSON" lines won't match the lesson's.</details>
<details><summary>Hint 9: "catches every kind of error" or "a kind of ValueError"?</summary>Write exactly <code>except ValidationError as err:</code>. A broader <code>except</code> would hide bugs in your own code as if they were bad lines.</details>
<details><summary>Hint 10: "The lists are shared between calls"?</summary>Make <code>orders = []</code> and <code>report = []</code> the first lines inside the function. Not as default values in the def line, and not outside the function.</details>

<details><summary>Hint 11: "refused order" or "accepted order"?</summary>Your <code>load_orders</code> may be fine: the check ran it on the partner's real <code>orders.jsonl</code>, and <code>Order</code> gave a different answer than the lesson. For "refused order", look for an extra rule in <code>Order</code> that's too strict (like <code>lt=</code> or <code>le=</code>, or a <code>max_length</code>). For "accepted order", a rule is missing or too loose: check each field's type and its <code>Field(...)</code>. The lesson's <em>Your project</em> shows the report you should get.</details>
<details><summary>Hint 12: "gave back None, which means no `return` line ran"?</summary>After the loop, lined up with <code>for</code>, write <code>return orders, report</code>. A function without a <code>return</code> gives back <code>None</code>.</details>

## Task 4: Save the clean orders

<details><summary>Hint 1</summary>Type hints: <code>def clean_export(source: Path, target: Path) -&gt; list[str]:</code>. Then <code>orders, report = load_orders(source)</code>.</details>
<details><summary>Hint 2</summary><code>with open(target, "w", encoding="utf-8") as f:</code> and inside it <code>for order in orders:</code> with <code>f.write(order.model_dump_json() + "\n")</code>. After the <code>with</code> block: <code>return report</code>.</details>
<details><summary>Hint 3: "Object of type date is not JSON serializable"?</summary><code>model_dump()</code> keeps dates as <code>date</code> objects, and <code>json.dumps</code> can't write those. Use <code>order.model_dump_json()</code>: Pydantic writes the dates as text.</details>
<details><summary>Hint 4: "That's str(order)" or "That's repr(order)"?</summary>Printing an order isn't JSON. Write <code>order.model_dump_json()</code>.</details>
<details><summary>Hint 5: "wrote every order on ONE line"?</summary>Add a newline after each order: <code>order.model_dump_json() + "\n"</code>.</details>
<details><summary>Hint 6: "didn't make the file" or "changed orders.jsonl"?</summary>Open <code>target</code> for writing, not <code>source</code>. <code>"w"</code> empties a file the moment it opens it. If your <code>orders.jsonl</code> got emptied, copy it back: <code>cp modules/python-pydantic/starter/orders.jsonl work/python-pydantic/orders.jsonl</code>.</details>

## Task 5 (optional): Rules types can't express

<details><summary>Hint 1: the email validator</summary>Under the fields, indented by 4: <code>@field_validator("email")</code>, then <code>@classmethod</code>, then <code>def check_email(cls, value: str) -&gt; str:</code>. Inside: <code>value = value.strip().lower()</code>, <code>parts = value.split("@")</code>, then <code>if len(parts) != 2 or parts[0] == "" or "." not in parts[1]:</code> and <code>raise ValueError("email must look like name@example.com")</code>. Last: <code>return value</code>.</details>
<details><summary>Hint 2: the dates validator</summary><code>@model_validator(mode="after")</code>, then <code>def check_dates(self):</code>. Inside: <code>if self.shipped_on is not None and self.shipped_on &lt; self.ordered_on:</code> and <code>raise ValueError("shipped_on can't be before ordered_on")</code>. Last: <code>return self</code>.</details>
<details><summary>Hint 3: "gave email=None"?</summary>The field validator has no <code>return value</code> at the end. Whatever a field validator gives back is what the field keeps.</details>
<details><summary>Hint 4: "gave back None instead of an Order"?</summary>The model validator has no <code>return self</code> at the end.</details>
<details><summary>Hint 5: "None can't be compared with a date"?</summary>Check <code>self.shipped_on is not None</code> before you compare: <code>if self.shipped_on is not None and self.shipped_on &lt; self.ordered_on:</code></details>
<details><summary>Hint 6: "Pydantic turns ValueError into a ValidationError"?</summary>Raise <code>ValueError</code>, not <code>TypeError</code> or your own error class.</details>
<details><summary>Hint 7: "uses an old Pydantic 1 name"?</summary>You used <code>@validator</code> or <code>@root_validator</code>, maybe from an old tutorial. Use <code>@field_validator("email")</code> with <code>@classmethod</code>, and <code>@model_validator(mode="after")</code>. The lesson's <em>Old Pydantic code</em> has the full table.</details>

## "crashed with ..." or every check fails

<details><summary>Hint 1</summary>Run <code>uv run python -i work/python-pydantic/solution.py</code>, make the same call, and read the traceback from the bottom up. The lesson's <em>Reading an error</em> has the usual ones.</details>
<details><summary>Hint 2</summary>If the file "crashed while loading", look at the bottom of <code>solution.py</code> for test lines like <code>print(load_orders(HERE / "orders.jsonl"))</code> and delete them. If it says "requires a type annotation", a field has no type: <code>quantity: int = Field(gt=0)</code>, not <code>quantity = Field(gt=0)</code>.</details>
<details><summary>Hint 3: "No module named 'pydantic'"?</summary>Use <code>uv run python</code>, not plain <code>python</code>. If that still fails, run <code>uv sync</code> in the course folder.</details>
