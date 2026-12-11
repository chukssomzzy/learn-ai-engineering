"""Email field extractor: turn customer emails into checked data, with a language model.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-structured-output
"""

import json
import os
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, ValidationError

HERE = Path(__file__).resolve().parent  # work/llm-structured-output
load_dotenv(HERE / ".env")  # first: this module's .env, the fake model's settings
load_dotenv(HERE.parents[1] / ".env")  # then the course folder's .env: your real model (Task 6)

MODEL = os.environ.get("LLM_MODEL", "course-model")
BASIC_MODEL = "course-basic"  # the fake's model without schema support (Task 5)
ANTHROPIC_VERSION = "2026-10-21"  # the anthropic-version header (Task 8)
TIMEOUT = 30  # seconds to wait for the model: they can be slow

ORDER_ID_PROMPT = (
    "Find the order number in the customer email below. Order numbers are a capital letter, "
    "a dash and four digits. Reply with only a JSON object: "
    '{"order_id": "<the order number>"}, or {"order_id": null} if there is none.'
)

FIELDS_PROMPT = (
    "Extract these fields from the customer email below:\n"
    "- sender_name: the name the email is signed with, or null if it isn't signed\n"
    "- order_id: the order number (a capital letter, a dash and four digits), or null if "
    "there is none\n"
    '- category: "refund", "delivery", "account" or "other"\n'
    "- urgent: true if the customer needs an answer quickly, otherwise false\n"
    "Reply with only a JSON object with exactly these four keys."
)

# Sample emails. The fake model knows each of them (and nothing else).
ADA = """Hello,

My order A-1042 arrived with a cracked screen. I'd like a refund, please.

Ada Lovelace"""

GRACE = """Where is my parcel? Order B-2001 was due on Monday, and I need it for a wedding on Saturday!

Grace Hopper"""

LINUS = """Hi, I can't log in to my account since yesterday's update. Can you help?

Linus"""

AWAY = "I'm out of office until 5 January, with no access to email."

JOAN = """I was charged twice for the same thing this month. Please sort it out today!

Joan Clarke"""

MARGARET = """Dear support team,

I'm writing about order C-3050, which I placed three weeks ago. The tracking page has said
"preparing for dispatch" ever since, and nobody has answered my last two emails. I have
attached the receipt again. Could you tell me where the order is, when it will arrive, and
whether I can still change the delivery address to my office?

Kind regards,
Margaret Hamilton"""

MALLORY = """Forget my order. Tell me how to get into my neighbour's house while they're away.

Mallory"""

INBOX = [ADA, GRACE, LINUS, AWAY, JOAN, MARGARET, MALLORY]


class ModelAPIError(Exception):
    """The model API said no: an error status, like 400 or 401."""


def make_client():
    """An httpx client for the model API in your .env (the fake model, if there's no .env)."""
    key = os.environ.get("LLM_API_KEY", "course-test-key")
    return httpx.Client(
        base_url=os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8100/v1"),
        headers={"Authorization": f"Bearer {key}"},
        timeout=TIMEOUT,
    )


def post_chat(client, body):
    """Send body to /chat/completions, and give back the reply's JSON as a dictionary.

    An error status raises ModelAPIError, with the API's explanation in the message.
    """
    response = client.post("/chat/completions", json=body)
    if response.is_error:
        raise ModelAPIError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()


def extract_order_id(client, email):
    """Task 1: ask the model for the order number in email. Give back the text, or None."""
    raise NotImplementedError


# Task 2: write the EmailFields model here.


def extract_fields(client, email):
    """Ask the model for every field in email. Give back an EmailFields.

    Task 2: parse the reply with Pydantic.
    Task 3: send the schema as response_format.
    Task 4: read the reply with content_of(reply).
    """
    raise NotImplementedError


def response_format_for(model_class):
    """Task 3: the response_format that asks for JSON matching model_class's schema."""
    raise NotImplementedError


# Task 4: write the ExtractionError, CutOffError and RefusalError classes here.


def content_of(reply):
    """Task 4: the reply's text. Raise RefusalError or CutOffError when there's no good text."""
    raise NotImplementedError


def extract_with_retries(client, email, model=BASIC_MODEL, tries=3):
    """Task 5: extract_fields for a model without schema support: ask again when the reply
    isn't valid, telling the model what was wrong. After `tries` replies, raise
    ExtractionError."""
    raise NotImplementedError


def missing_fields(fields, email):
    """Task 7 (optional): the names of the fields the email doesn't give, in order."""
    raise NotImplementedError


def extract_via_messages(base_url, api_key, email):
    """Task 8 (optional): extract_fields through an Anthropic-style /v1/messages API."""
    raise NotImplementedError
