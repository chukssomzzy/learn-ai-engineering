"""Validate messy orders from a partner shop.

Each task in the lesson's "Your project" section adds to this file.
Write the Order model's fields where its comment says, and replace each
`raise NotImplementedError` with your own code.
Try your code with:   uv run python -i work/python-pydantic/solution.py
Check your work with: uv run course check python-pydantic
"""

from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

# The folder this file is in. It holds orders.jsonl, the partner's export:
#   >>> load_orders(HERE / "orders.jsonl")
HERE = Path(__file__).parent


class Order(BaseModel):
    """One order from the partner's export."""

    # Task 1: list the fields here, one per line, like:  item: str
    # Task 2: add the rules for item and quantity.
    # Task 5 (optional): add the validators here, under the fields.


# Task 2
def reasons(error):
    """Turn a ValidationError into a list of short "field: why" texts, one per problem.

    When the problem is the whole record (loc is empty, as for broken JSON), give just the message.
    Task 2 also asks you to add type hints to the def line.

    reasons(error) -> ['quantity: Input should be greater than 0']
    reasons(error) -> ['Invalid JSON: EOF while parsing an object at line 1 column 45']
    """
    raise NotImplementedError


# Task 3
def load_orders(path):
    """Read a JSON Lines file of orders. Return (orders, report).

    orders: an Order for each good line, in the order of the file.
    report: a "line N: reason" text for each problem on each bad line. Lines count from 1.
    Blank lines are skipped, and still counted. One bad line never stops the others.
    Task 3 also asks you to add type hints to the def line.

    load_orders(HERE / "orders.jsonl") -> ([Order(order_id=1001, ...), ...],
                                           ['line 3: quantity: Input should be greater than 0', ...])
    """
    raise NotImplementedError


# Task 4
def clean_export(source, target):
    """Load the orders in `source`, save the good ones to `target`, and return the report.

    `target` gets one line of JSON per good order, written with order.model_dump_json().
    Task 4 also asks you to add type hints to the def line.

    clean_export(HERE / "orders.jsonl", HERE / "clean.jsonl") -> ['line 3: quantity: ...', ...]
    """
    raise NotImplementedError
