"""Fast fetcher: fetch many items from the fake API at once.

Start the fake API first, in a second terminal, and leave it running:

    python work/python-async/fake_api.py

Each task replaces a `raise NotImplementedError` line below with your code.
"""

import asyncio
import time

import httpx

API = "http://127.0.0.1:8765"


async def fetch_one(client, url):
    """Task 1: GET url with the client you're given, and give back the JSON data.

    If the answer's status says the request failed (400 or more), raise an error:
    response.raise_for_status() does that for you.
    """
    raise NotImplementedError


async def fetch_all(client, urls):
    """Task 2: fetch every url at the same time, with fetch_one.

    Give back a list of their data, in the same order as urls.
    """
    raise NotImplementedError


async def fetch_items(base_url, ids):
    """Task 3: open ONE client and fetch base_url/items/<id> for every id, at the same time.

    Give back a list of the items' data, in the same order as ids.
    """
    raise NotImplementedError


async def fetch_one_limited(client, url, semaphore):
    """Task 4: fetch_one, but only while holding the semaphore."""
    raise NotImplementedError


async def fetch_limited(client, urls, limit):
    """Task 4: like fetch_all, but never more than `limit` requests at once."""
    raise NotImplementedError


async def fetch_safely(client, urls, limit):
    """Task 5: like fetch_limited, but a failed request doesn't stop the others.

    Give back two lists: the data from every request that worked, and the urls that failed.
    """
    raise NotImplementedError


async def fetch_with_retry(client, url, attempts=3, delay=0.1):
    """Task 6 (optional): fetch_one, trying again when the server answers 429 (too many requests)
    or 500 or more.

    Try at most `attempts` times. Wait `delay` seconds before the 2nd try, twice as
    long before the 3rd, and so on. If the last try fails too, raise its error.
    """
    raise NotImplementedError


def main():
    """Fetch items 1 to 10 and say how long it took. Run this file once Task 3 passes."""
    start = time.perf_counter()
    items = asyncio.run(fetch_items(API, range(1, 11)))
    for item in items:
        print(item)
    print(f"Fetched {len(items)} items in {time.perf_counter() - start:.1f} seconds")


if __name__ == "__main__":
    main()
