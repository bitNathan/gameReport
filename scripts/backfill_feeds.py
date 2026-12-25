"""Fill feed, page, overall_rank and run_id for rows stored without them.

Early JSONL lines don't say which feed they came from. Feeds were fetched in
RUN_ENDPOINTS order, so in a run with every feed present the nth line is the
nth endpoint. Runs with missing feeds are left alone. The JSONL is only read,
and timestamps are stored as they are. Backs up the database first.

    python scripts/backfill_feeds.py
"""
import argparse
import contextlib
import json
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from grpt.write_to_sqlite import write_to_sqlite  # noqa: E402

# What those runs fetched, in order. Not the current ENDPOINTS: don't update
# this, any other list would mislabel them
RUN_ENDPOINTS = [
    "https://itch.io/games.xml",
    "https://itch.io/games.xml?page=2",
    "https://itch.io/games.xml?page=3",
    "https://itch.io/games/platform-android.xml",
    "https://itch.io/games/platform-android.xml?page=2",
    "https://itch.io/games/platform-android.xml?page=3",
    "https://itch.io/games/platform-ios.xml",
    "https://itch.io/games/platform-ios.xml?page=2",
    "https://itch.io/games/platform-ios.xml?page=3",
    "https://itch.io/games/genre-action.xml",
    "https://itch.io/games/genre-adventure.xml",
    "https://itch.io/games/genre-platformer.xml",
    "https://itch.io/games/genre-puzzle.xml",
    "https://itch.io/games/genre-shooter.xml",
    "https://itch.io/games/genre-simulation.xml",
    "https://itch.io/games/genre-sports.xml",
    "https://itch.io/games/genre-strategy.xml",
    "https://itch.io/games/genre-visual-novel.xml",
    "https://itch.io/games/genre-rpg.xml",
    "https://itch.io/games/tag-card-game.xml",
    "https://itch.io/games/tag-educational.xml",
    "https://itch.io/games/tag-fighting.xml",
    "https://itch.io/games/tag-interactive-fiction.xml",
    "https://itch.io/games/tag-racing.xml",
    "https://itch.io/games/tag-rhythm.xml",
    "https://itch.io/games/tag-survival.xml",
    "https://itch.io/games/new-and-popular.xml",
    "https://itch.io/games/new-and-popular.xml?page=2",
    "https://itch.io/games/new-and-popular.xml?page=3",
    "https://itch.io/games/new-and-popular/platform-android.xml",
    "https://itch.io/games/new-and-popular/platform-android.xml?page=2",
    "https://itch.io/games/new-and-popular/platform-android.xml?page=3",
    "https://itch.io/games/new-and-popular/platform-ios.xml",
    "https://itch.io/games/new-and-popular/platform-ios.xml?page=2",
    "https://itch.io/games/new-and-popular/platform-ios.xml?page=3",
    "https://itch.io/games/new-and-popular/genre-action.xml",
    "https://itch.io/games/new-and-popular/genre-adventure.xml",
    "https://itch.io/games/new-and-popular/genre-platformer.xml",
    "https://itch.io/games/new-and-popular/genre-puzzle.xml",
    "https://itch.io/games/new-and-popular/genre-shooter.xml",
    "https://itch.io/games/new-and-popular/genre-simulation.xml",
    "https://itch.io/games/new-and-popular/genre-sports.xml",
    "https://itch.io/games/new-and-popular/genre-strategy.xml",
    "https://itch.io/games/new-and-popular/genre-visual-novel.xml",
    "https://itch.io/games/new-and-popular/genre-rpg.xml",
    "https://itch.io/games/new-and-popular/tag-card-game.xml",
    "https://itch.io/games/new-and-popular/tag-educational.xml",
    "https://itch.io/games/new-and-popular/tag-fighting.xml",
    "https://itch.io/games/new-and-popular/tag-interactive-fiction.xml",
    "https://itch.io/games/new-and-popular/tag-racing.xml",
    "https://itch.io/games/new-and-popular/tag-rhythm.xml",
    "https://itch.io/games/new-and-popular/tag-survival.xml",
    "https://itch.io/games/top-sellers.xml",
    "https://itch.io/games/top-sellers/platform-android.xml",
    "https://itch.io/feed/featured.xml",
    "https://itch.io/feed/new.xml",
    "https://itch.io/games/top-sellers/made-with-godot.xml",
    "https://itch.io/games/top-sellers/made-with-unity.xml",
    "https://itch.io/games/top-sellers/made-with-gamemaker.xml",
    "https://itch.io/games/top-sellers/made-with-pico-8.xml",
    "https://itch.io/game-assets/top-sellers.xml",
    "https://itch.io/game-assets/new-and-popular.xml",
]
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
        for run in runs if len(run) == len(RUN_ENDPOINTS)
        for timestamp, url in zip(run, RUN_ENDPOINTS)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path,
                        default=REPO / "data" / "data.jsonl")
    parser.add_argument("--db", type=Path, default=REPO / "data" / "data.db")
    args = parser.parse_args()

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
