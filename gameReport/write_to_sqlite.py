import contextlib
import json
import sqlite3
import os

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
    PRIMARY KEY (timestamp_retrieved, id)
) STRICT
"""

# TODO items with null id or timestamp are dropped silently
INSERT_GAME_RECORD = """
INSERT OR IGNORE INTO game_records (
    timestamp_retrieved, id, slug, rank, link, developer, name,
    description, tags, full_price_cents, currency, discount_percent,
    is_free, platforms, publish_date, last_updated_date
) VALUES (
    :timestamp_retrieved, :id, :slug, :rank, :link, :developer, :name,
    :description, :tags, :full_price_cents, :currency, :discount_percent,
    :is_free, :platforms, :publish_date, :last_updated_date
)
"""


def _rows(path):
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
                yield {
                    **record,
                    "tags": json.dumps(record["tags"], ensure_ascii=False),
                    "platforms": json.dumps(record["platforms"]),
                }


def write_to_sqlite(source_path="data/data.jsonl", out_path="data/data.db"):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    con = sqlite3.connect(out_path)
    with contextlib.closing(con):
        con.execute(CREATE_GAME_RECORDS)
        con.autocommit = False
        with con:
            con.executemany(INSERT_GAME_RECORD, _rows(source_path))
        con.autocommit = True
        con.execute("PRAGMA optimize")
