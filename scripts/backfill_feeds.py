"""Fill feed, page, overall_rank and run_id for rows stored without them.

Early JSONL lines don't say which feed they came from. Feeds are fetched in
ENDPOINTS order, so in a run with every feed present the nth line is the nth
endpoint. Runs with missing feeds are left alone. The JSONL is only read, and
timestamps are stored as they are. Backs up the database first.

    python scripts/backfill_feeds.py
"""
import argparse
import contextlib
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from grpt.itch_endpoints import ENDPOINTS  # noqa: E402
from grpt.write_to_sqlite import write_to_sqlite  # noqa: E402

# the ENDPOINTS those runs used; any other list would mislabel them
ENDPOINTS_SHA256 = (
    "6f41f5ec55063b216fd57b4ede26885c9e283071e3ca9468b1c2a4ccc86b04e9"
)
RUN_GAP = timedelta(minutes=10)


def _same_run(previous: str, current: str) -> bool:
    a, b = datetime.fromisoformat(previous), datetime.fromisoformat(current)
    # timestamps changed from UTC to local between two runs
    if (a.tzinfo is None) != (b.tzinfo is None):
        return False
    return b - a < RUN_GAP


def complete_run_feeds(source_path) -> dict[str, tuple[str, str]]:
    """Maps timestamp_retrieved to (url, run_id) for each complete run

    run_id is the run's first timestamp.
    """
    runs = []
    with open(source_path, encoding="utf-8") as f:
        for line in f:
            records = json.loads(line) if line.strip() else None
            if not isinstance(records, list) or not records:
                continue
            timestamp = records[0]["timestamp_retrieved"]
            if not timestamp or records[0].get("feed"):
                continue
            if not runs or not _same_run(runs[-1][-1], timestamp):
                runs.append([])
            runs[-1].append(timestamp)
    return {
        timestamp: (url, run[0])
        for run in runs if len(run) == len(ENDPOINTS)
        for timestamp, url in zip(run, ENDPOINTS)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path,
                        default=REPO / "data" / "data.jsonl")
    parser.add_argument("--db", type=Path, default=REPO / "data" / "data.db")
    args = parser.parse_args()

    digest = hashlib.sha256("\n".join(ENDPOINTS).encode()).hexdigest()
    if digest != ENDPOINTS_SHA256:
        sys.exit("ENDPOINTS has changed since the runs this script labels;"
                 " run it with the original itch_endpoints.py")
    if not args.db.is_file():
        sys.exit(f"no such file: {args.db}")
    backup = args.db.with_name(args.db.name + ".pre-feeds.bak")
    if backup.exists():
        sys.exit(f"backup already exists: {backup}")

    feeds = complete_run_feeds(args.source)
    with (contextlib.closing(sqlite3.connect(args.db)) as con,
          contextlib.closing(sqlite3.connect(backup)) as copy):
        con.backup(copy)
    write_to_sqlite(args.source, args.db, feeds)
    runs = len({run_id for _, run_id in feeds.values()})
    print(f"labelled {len(feeds)} feeds from {runs} complete runs;"
          f" backup: {backup}")


if __name__ == "__main__":
    main()
