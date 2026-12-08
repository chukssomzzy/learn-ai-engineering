"""The library app's commands. Inside the app container, run:

    python -m library serve                     start the web server (the container does this)
    python -m library list                      print every book
    python -m library add TITLE AUTHOR YEAR     add a book

From your terminal, run them in the app container with docker compose exec:

    docker compose exec app python -m library list
"""

import argparse
import sys

from library import db, web


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m library", description="A small library app.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="start the web server on port 8000")
    commands.add_parser("list", help="print every book")
    add = commands.add_parser("add", help="add a book")
    add.add_argument("title")
    add.add_argument("author")
    add.add_argument("year", type=int)
    args = parser.parse_args(argv)

    try:
        conn = db.connect()
        db.create_tables(conn)
    except db.SetupError as exc:
        print(f"Library app error: {exc}", file=sys.stderr)
        return 1

    if args.command == "serve":
        conn.close()
        web.serve()
    elif args.command == "add":
        book_id = db.add_book(conn, args.title, args.author, args.year)
        print(f"Added book {book_id}: {args.title} by {args.author} ({args.year})")
    else:
        books = db.all_books(conn)
        for book in books:
            print(f"{book['id']}. {book['title']} by {book['author']} ({book['year']})")
        if not books:
            print("No books yet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
