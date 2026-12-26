import json
import sqlite3
from pathlib import Path

import pytest

from grpt import __main__ as grpt_main
from grpt.feed import feed_fields
from grpt.itch_endpoints import ENDPOINTS
from grpt.write_to_sqlite import write_to_sqlite
from scripts.backfill_feeds import RUN_ENDPOINTS, complete_run_feeds

FIXTURES = Path(__file__).parent / "fixtures"
SOURCE = FIXTURES / "parsed_xml.jsonl"
NEW_COLUMNS = ("feed", "page", "overall_rank", "run_id")


def _query(db, sql):
    con = sqlite3.connect(db)
    rows = con.execute(sql).fetchall()
    con.close()
    return rows


def _run(day, count, suffix=""):
    """A run's JSONL lines: one feed of one record per second"""
    return [
        [{"timestamp_retrieved":
          f"2026-12-{day}T04:{i // 60:02}:{i % 60:02}{suffix}"}]
        for i in range(count)
    ]


@pytest.mark.parametrize("url, rank, expected", [
    ("https://itch.io/games.xml", 5, ("games", 1, 5)),
    ("https://itch.io/games.xml?page=2", 1, ("games", 2, 37)),
    ("https://itch.io/games/new-and-popular/platform-ios.xml?page=3", 36,
     ("games/new-and-popular/platform-ios", 3, 108)),
])
def test_feed_fields(url, rank, expected):
    fields = feed_fields(url, rank, "run")
    assert tuple(fields[c] for c in NEW_COLUMNS) == (*expected, "run")


def test_popular_lists_are_fetched_three_pages_deep():
    pages = {}
    for url in ENDPOINTS:
        fields = feed_fields(url, 1, "run")
        pages.setdefault(fields["feed"], []).append(fields["page"])

    popular = {feed: fetched for feed, fetched in pages.items()
               if feed == "games"
               or feed.startswith(("games/genre-", "games/tag-"))}
    assert len(popular) == 18
    assert all(fetched == [1, 2, 3] for fetched in popular.values())


def test_known_feeds_fill_only_new_columns_of_existing_rows(tmp_path):
    db = tmp_path / "data.db"
    # a table from before the feed columns existed
    con = sqlite3.connect(FIXTURES / "parsed_xml.db")
    con.execute("ATTACH ? AS new", (str(db),))
    schema = con.execute("SELECT sql FROM main.sqlite_master"
                         " WHERE name = 'game_records'").fetchone()[0]
    con.execute(schema.replace("game_records", "new.game_records", 1))
    con.execute("INSERT INTO new.game_records"
                " SELECT * FROM main.game_records")
    con.commit()
    columns = ", ".join(
        r[1] for r in con.execute("PRAGMA main.table_info(game_records)")
        if r[1] not in NEW_COLUMNS)
    con.close()
    old = f"SELECT {columns} FROM game_records ORDER BY rowid"
    before = _query(db, old)

    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    timestamp = json.loads(lines[1])[0]["timestamp_retrieved"]
    url = "https://itch.io/games.xml?page=2"
    write_to_sqlite(SOURCE, db, {timestamp: (url, "run")})
    # a later plain import must not blank the columns again
    write_to_sqlite(SOURCE, db)

    assert _query(db, old) == before
    filled = _query(db, "SELECT DISTINCT timestamp_retrieved, feed, page,"
                        " overall_rank - rank, run_id FROM game_records"
                        " WHERE feed IS NOT NULL")
    assert filled == [(timestamp, "games", 2, 36, "run")]


def test_complete_run_feeds_skips_partial_runs(tmp_path):
    full = len(RUN_ENDPOINTS)
    lines = [
        {"timestamp": 1, "url": "https://itch.io/games.xml", "data": {}},
        [{"timestamp_retrieved": None}],
        *_run(14, full, "+00:00"),
        *_run(15, full - 3, "+00:00"),
        *_run(16, full),
        *_run(17, full - 1),
    ]
    source = tmp_path / "data.jsonl"
    source.write_text("".join(json.dumps(x) + "\n" for x in lines))

    feeds = complete_run_feeds(source)

    assert len(feeds) == 2 * full
    assert feeds["2026-12-14T04:00:01+00:00"] == (
        RUN_ENDPOINTS[1], "2026-12-14T04:00:00+00:00")
    assert feeds["2026-12-16T04:00:02"] == (
        RUN_ENDPOINTS[2], "2026-12-16T04:00:00")


def test_run_stores_feed_columns(tmp_path, monkeypatch):
    class Response:
        content = (FIXTURES / "feeds/games_page2.xml").read_bytes()

    (tmp_path / "config.toml").write_text(f'OUTPUT_DIR="{tmp_path}"')
    monkeypatch.setenv("GAME_REPORT_CONFIG", str(tmp_path / "config.toml"))
    monkeypatch.setenv("NTFY_NAME", "unused")
    monkeypatch.setattr(grpt_main, "ntfy", lambda *a, **k: None)
    monkeypatch.setattr(grpt_main, "fetch", lambda *a, **k: (Response, 1))
    monkeypatch.setattr(grpt_main, "REQUEST_TIME_SLEEP", 0)
    monkeypatch.setattr(grpt_main, "ENDPOINTS", [
        "https://itch.io/games.xml", "https://itch.io/games.xml?page=2"])

    grpt_main.main()

    rows = _query(tmp_path / "data.db",
                  "SELECT feed, page, min(overall_rank - rank),"
                  " max(overall_rank - rank) FROM game_records GROUP BY page")
    assert rows == [("games", 1, 0, 0), ("games", 2, 36, 36)]
    assert _query(tmp_path / "data.db",
                  "SELECT count(DISTINCT run_id) FROM game_records") == [(1,)]
