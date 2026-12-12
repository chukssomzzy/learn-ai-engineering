"""Task 6: run your email field extractor on a real model.

Don't run this file yourself: run

    uv run course live llm-structured-output

That command reads the .env in the course folder, runs this file with your real model, and
records each call (no key, no email text) in live_run.json. You don't need to change this file.
"""

import re
import time

import httpx
from pydantic import ValidationError

from solution import (
    GRACE, JOAN, LINUS, MODEL, ExtractionError, ModelAPIError,
    extract_fields, extract_with_retries, make_client,
)

EMAILS = {"GRACE": GRACE, "LINUS": LINUS, "JOAN": JOAN}

# What the fake model gives for the same emails, to compare with.
FAKE = {
    "GRACE": "sender_name='Grace Hopper', order_id='B-2001', category='delivery', urgent=True",
    "LINUS": "sender_name='Linus', order_id=None, category='account', urgent=False",
    "JOAN": "sender_name='Joan Clarke', order_id='A-1000', category='refund', urgent=True",
}

# Asking again without a schema can't fix these: a wrong key (401, 403), a model name the
# provider doesn't have (404), too many requests (429), or a provider that couldn't be reached
# or failed (502: course live answers it when, for example, Ollama isn't running).
GIVE_UP = {401, 403, 404, 429, 502}


def status_of(err):
    """The status code in a ModelAPIError's message, like 400 in 'answered 400: ...'."""
    found = re.search(r"answered (\d+)", str(err))
    return int(found.group(1)) if found else None


def extract(client, email, schema_works):
    """extract_fields (Tasks 3-4), or extract_with_retries (Task 5) if the schema doesn't work."""
    if not schema_works:
        return extract_with_retries(client, email, model=MODEL), "with retries"
    try:
        return extract_fields(client, email), "with the schema"
    except ModelAPIError as err:
        if status_of(err) in GIVE_UP:
            raise
        print(f"   The API said no to the schema: {str(err)[:300]}")
    except ValidationError as err:
        print(f"   The reply didn't fit EmailFields: {str(err).splitlines()[0]}")
    print("   Asking again without a schema, with retries (Task 5).")
    return extract_with_retries(client, email, model=MODEL), "with retries"


def main():
    print(f"Model: {MODEL}")
    schema_works = True  # until the model shows it doesn't: then the rest go with retries
    with make_client() as client:
        for name, email in EMAILS.items():
            print(f"\n{name}:")
            started = time.perf_counter()
            try:
                fields, how = extract(client, email, schema_works)
            except (ExtractionError, ModelAPIError, httpx.HTTPError) as err:
                print(f"   {type(err).__name__}: {str(err)[:300]}")
                if isinstance(err, ModelAPIError) and status_of(err) == 429:
                    print("   429 is the free tier's rate limit: wait a minute, then run it again.")
                if isinstance(err, ModelAPIError) and "couldn't reach" in str(err):
                    print("   course live couldn't reach your provider. With Ollama, start it on "
                          "the machine your code runs on.")
                continue
            seconds = time.perf_counter() - started
            schema_works = how == "with the schema"
            print(f"   real: {fields!r}")
            print(f"   fake: EmailFields({FAKE[name]})")
            print(f"   ({how}, {seconds:.1f} seconds)")


if __name__ == "__main__":
    main()
