"""Reference solution for python-pydantic: validate a messy partner export, in 5 tasks.

Written the way the lesson teaches, so tests can swap in a single mistaken part with
`write(learner, name=code)`. The Order model is FIELDS (Tasks 1 and 2) plus VALIDATORS
(Task 5, optional) inside one class; the functions live in FUNCTIONS.
"""

from pathlib import Path

HEADER = '''"""Validate messy orders from a partner shop."""

from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

HERE = Path(__file__).parent
'''

ORDER_HEAD = '''

class Order(BaseModel):
    """One order from the partner's export."""
'''

FIELDS = '''
    order_id: int
    email: str
    item: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    ordered_on: date
    shipped_on: date | None = None
'''

VALIDATORS = '''
    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        value = value.strip().lower()
        parts = value.split("@")
        if len(parts) != 2 or parts[0] == "" or "." not in parts[1]:
            raise ValueError("email must look like name@example.com")
        return value

    @model_validator(mode="after")
    def check_dates(self):
        if self.shipped_on is not None and self.shipped_on < self.ordered_on:
            raise ValueError("shipped_on can't be before ordered_on")
        return self
'''

FUNCTIONS = {
    "reasons": '''

def reasons(error: ValidationError) -> list[str]:
    found = []
    for problem in error.errors():
        where = ".".join([str(part) for part in problem["loc"]])
        if where:
            found.append(f"{where}: {problem['msg']}")
        else:
            found.append(problem["msg"])
    return found
''',
    "load_orders": '''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    orders = []
    report = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, start=1):
        if line.strip() == "":
            continue
        try:
            orders.append(Order.model_validate_json(line))
        except ValidationError as err:
            for reason in reasons(err):
                report.append(f"line {number}: {reason}")
    return orders, report
''',
    "clean_export": '''

def clean_export(source: Path, target: Path) -> list[str]:
    orders, report = load_orders(source)
    with open(target, "w", encoding="utf-8") as f:
        for order in orders:
            f.write(order.model_dump_json() + "\\n")
    return report
''',
}

# What the parts look like before they're written (as in the starter).
STUBS = {
    "fields": "",
    "validators": "",
    "reasons": '''

def reasons(error):
    """Task 2."""
    raise NotImplementedError
''',
    "load_orders": '''

def load_orders(path):
    """Task 3."""
    raise NotImplementedError
''',
    "clean_export": '''

def clean_export(source, target):
    """Task 4."""
    raise NotImplementedError
''',
}


def build(**replace: str) -> str:
    """The reference solution as text, with some parts replaced.

    Parts: fields, validators (both inside Order), Order (the whole class), the functions in
    FUNCTIONS, header, and extra (added at the end). A replacement of "" leaves the part out.
    """
    fields = replace.get("fields", FIELDS)
    validators = replace.get("validators", VALIDATORS)
    order = replace.get("Order", ORDER_HEAD + fields + validators)
    functions = {**FUNCTIONS, **{k: v for k, v in replace.items() if k in FUNCTIONS}}
    return (replace.get("header", HEADER) + order + "".join(functions.values())
            + replace.get("extra", ""))


SOLUTION = build()
REQUIRED_ONLY = build(validators="")


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some parts replaced."""
    (learner / "work/python-pydantic/solution.py").write_text(build(**replace))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional validators aren't written."""
    write(learner, validators="")


def break_it(learner: Path) -> None:
    """A wrong solution: load_orders() stops at the first bad line."""
    write(learner, load_orders='''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    orders = []
    report = []
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        for number, line in enumerate(lines, start=1):
            if line.strip() == "":
                continue
            orders.append(Order.model_validate_json(line))
    except ValidationError as err:
        for reason in reasons(err):
            report.append(f"line {number}: {reason}")
    return orders, report
''')
