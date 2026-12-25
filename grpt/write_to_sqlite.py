import contextlib
import json
import sqlite3
import os

from grpt.feed import feed_fields

# one column per GameRecord field; lists are stored as JSON text
CREATE_GAME_RECORDS = """
CREATE TABLE IF NOT EXISTS game_records (
    timestamp_retrieved TEXT,
    id INTEGER,
    slug TEXT,
    rank INTEGER,
    link TEXT,
    developer TEXT,
    name TEXT,
    description TEXT,
    tags TEXT,
    full_price_cents INTEGER,
    currency TEXT,
    discount_percent INTEGER,
    is_free INTEGER,
    platforms TEXT,
    publish_date TEXT,
    last_updated_date TEXT,
    feed TEXT,
    page INTEGER,
    overall_rank INTEGER,
    run_id TEXT,
    PRIMARY KEY (timestamp_retrieved, id)
) STRICT
"""

# columns that tables made by earlier versions don't have
FEED_COLUMNS = {
    "feed": "TEXT",
    "page": "INTEGER",
    "overall_rank": "INTEGER",
    "run_id": "TEXT",
}

# rows already stored are left as they are, except that empty feed columns
# are filled when the feed is known
# TODO items with null id or timestamp are dropped silently
INSERT_GAME_RECORD = """
INSERT OR IGNORE INTO game_records (
    timestamp_retrieved, id, slug, rank, link, developer, name,
    description, tags, full_price_cents, currency, discount_percent,
    is_free, platforms, publish_date, last_updated_date,
    feed, page, overall_rank, run_id
) VALUES (
    :timestamp_retrieved, :id, :slug, :rank, :link, :developer, :name,
    :description, :tags, :full_price_cents, :currency, :discount_percent,
    :is_free, :platforms, :publish_date, :last_updated_date,
    :feed, :page, :overall_rank, :run_id
)
ON CONFLICT (timestamp_retrieved, id) DO UPDATE SET
    feed = excluded.feed,
    page = excluded.page,
    overall_rank = excluded.overall_rank,
    run_id = excluded.run_id
WHERE game_records.feed IS NULL AND excluded.feed IS NOT NULL
"""


def _rows(path, known_feeds):
    """Yields each GameRecord in a JSONL file of GameRecord lists

    Skips old format lines, which hold one {timestamp, url, data} object
    """
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            records = json.loads(line)
            if not isinstance(records, list):
                continue
            for record in records:
                known = known_feeds.get(record["timestamp_retrieved"])
                if known and not record.get("feed"):
                    url, run_id = known
                    record.update(feed_fields(url, record["rank"], run_id))
                yield {
                    **dict.fromkeys(FEED_COLUMNS),
                    **record,
                    "tags": json.dumps(record["tags"], ensure_ascii=False),
                    "platforms": json.dumps(record["platforms"]),
                }


def _add_missing_columns(con):
    existing = {row[1] for row in
                con.execute("PRAGMA table_info(game_records)")}
    for name, type_ in FEED_COLUMNS.items():
        if name not in existing:
            con.execute(f"ALTER TABLE game_records ADD COLUMN {name} {type_}")


def write_to_sqlite(source_path="data/data.jsonl", out_path="data/data.db",
                    known_feeds=None):
    """Imports a JSONL file of GameRecord lists into game_records

    known_feeds maps timestamp_retrieved to (url, run_id), for records
    saved without their feed; see scripts/backfill_feeds.py
    """
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    con = sqlite3.connect(out_path)
    with contextlib.closing(con):
        con.execute(CREATE_GAME_RECORDS)
        _add_missing_columns(con)
        con.autocommit = False
        with con:
            con.executemany(
                INSERT_GAME_RECORD, _rows(source_path, known_feeds or {})
            )
        con.autocommit = True
        con.execute("PRAGMA optimize")
