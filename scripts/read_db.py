"""Print the contents of a gameReport SQLite file, one row at a time.

Opens the file read-only, so it is safe to point at the golden test fixture.

    python scripts/read_db.py                      # golden test fixture
    python scripts/read_db.py data/data.db --limit 5
"""
import argparse
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_DB = REPO / "tests" / "fixtures" / "parsed_xml.db"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("db", nargs="?", type=Path, default=DEFAULT_DB)
    parser.add_argument("--table", help="only this table")
    parser.add_argument("--limit", type=int, help="rows to show per table")
    args = parser.parse_args()

    if not args.db.is_file():
        sys.exit(f"no such file: {args.db}")
    uri = args.db.resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row

    tables = [args.table] if args.table else [
        name for (name,) in con.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
            " AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    for table in tables:
        count = con.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
        print(f"== {table}: {count} rows")
        query = f'SELECT * FROM "{table}" LIMIT ?'
        for i, row in enumerate(con.execute(query, (
                args.limit if args.limit is not None else -1,)), 1):
            print(f"-- row {i}")
            width = max(len(key) for key in row.keys())
            for key in row.keys():
                print(f"  {key:<{width}}  {row[key]!r}")
    con.close()


if __name__ == "__main__":
    main()
