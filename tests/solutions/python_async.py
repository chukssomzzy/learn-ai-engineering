"""Reference solution for python-async: a fast fetcher built in 6 tasks.

Written the way the lesson teaches, so tests can swap in a single mistaken function with
`write(learner, name=code)`. Each function lives in PARTS, in the starter's order.
"""

from pathlib import Path

HEADER = '''"""Fast fetcher: fetch many items from the fake API at once."""

import asyncio
import time

import httpx

API = "http://127.0.0.1:8765"
'''

PARTS = {
    "fetch_one": '''

async def fetch_one(client, url):
    response = await client.get(url)
    response.raise_for_status()
    return response.json()
''',
    "fetch_all": '''

async def fetch_all(client, urls):
    jobs = []
    for url in urls:
        jobs.append(fetch_one(client, url))
    return await asyncio.gather(*jobs)
''',
    "fetch_items": '''

async def fetch_items(base_url, ids):
    urls = []
    for item_id in ids:
        urls.append(f"{base_url}/items/{item_id}")
    async with httpx.AsyncClient(timeout=10) as client:
        return await fetch_all(client, urls)
''',
    "fetch_one_limited": '''

async def fetch_one_limited(client, url, semaphore):
    async with semaphore:
        return await fetch_one(client, url)
''',
    "fetch_limited": '''

async def fetch_limited(client, urls, limit):
    semaphore = asyncio.Semaphore(limit)
    jobs = []
    for url in urls:
        jobs.append(fetch_one_limited(client, url, semaphore))
    return await asyncio.gather(*jobs)
''',
    "fetch_safely": '''

async def fetch_safely(client, urls, limit):
    semaphore = asyncio.Semaphore(limit)
    jobs = []
    for url in urls:
        jobs.append(fetch_one_limited(client, url, semaphore))
    results = await asyncio.gather(*jobs, return_exceptions=True)
    items = []
    failed = []
    for url, result in zip(urls, results):
        if isinstance(result, Exception):
            failed.append(url)
        else:
            items.append(result)
    return items, failed
''',
    "fetch_with_retry": '''

async def fetch_with_retry(client, url, attempts=3, delay=0.1):
    for attempt in range(1, attempts + 1):
        try:
            return await fetch_one(client, url)
        except httpx.HTTPStatusError as err:
            status = err.response.status_code
            if (status != 429 and status < 500) or attempt == attempts:
                raise
        await asyncio.sleep(delay)
        delay = delay * 2
''',
}

FOOTER = '''

def main():
    """Fetch items 1 to 10 and say how long it took. Run this file once Task 3 passes."""
    start = time.perf_counter()
    items = asyncio.run(fetch_items(API, range(1, 11)))
    for item in items:
        print(item)
    print(f"Fetched {len(items)} items in {time.perf_counter() - start:.1f} seconds")


if __name__ == "__main__":
    main()
'''

# What the optional task looks like before it's written (as in the starter).
STUBS = {
    "fetch_with_retry": '''

async def fetch_with_retry(client, url, attempts=3, delay=0.1):
    """Task 6 (optional)."""
    raise NotImplementedError
''',
}


def build(**replace: str) -> str:
    """The reference solution as text, with some functions replaced.

    A replacement can be any code: "" leaves the function out, and `extra=...` adds code
    after the functions (before main).
    """
    parts = {**PARTS, **{k: v for k, v in replace.items() if k in PARTS}}
    return HEADER + "".join(parts.values()) + replace.get("extra", "") + FOOTER


SOLUTION = build()


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some functions replaced."""
    (learner / "work/python-async/solution.py").write_text(build(**replace))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional one is still the starter stub."""
    write(learner, **STUBS)


def break_it(learner: Path) -> None:
    """A wrong solution: fetch_all awaits each request in turn, so nothing overlaps."""
    write(learner, fetch_all='''

async def fetch_all(client, urls):
    results = []
    for url in urls:
        results.append(await fetch_one(client, url))
    return results
''')
