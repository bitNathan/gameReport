import json
import sqlite3
from pathlib import Path

from grpt.write_to_sqlite import write_to_sqlite

FIXTURES = Path(__file__).parent / "fixtures"
# data.jsonl format: one list of GameRecords per feed
SOURCE_RECORDS = FIXTURES / "parsed_xml.jsonl"
# made from SOURCE_RECORDS by write_to_sqlite; see scripts/read_db.py
GOLDEN_DB = FIXTURES / "parsed_xml.db"


# GOLDEN_DB predates these, and SOURCE_RECORDS has no value for them
FEED_COLUMNS = dict.fromkeys(("feed", "page", "overall_rank", "run_id"))


def _read_rows(db_path):
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro",
                          uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM game_records"
                       " ORDER BY timestamp_retrieved, rank")
    records = [{**FEED_COLUMNS, **dict(row)} for row in rows]
    con.close()
    return records


def test_rows_match_golden_db(tmp_path):
    write_to_sqlite(SOURCE_RECORDS, tmp_path / "data.db")

    rows = _read_rows(tmp_path / "data.db")
    golden = _read_rows(GOLDEN_DB)
    assert len(rows) == len(golden)
    for row, expected in zip(rows, golden):
        feed = expected["timestamp_retrieved"]
        assert row == expected, f"{feed} rank {expected['rank']}"


def test_golden_db_has_every_record():
    lines = SOURCE_RECORDS.read_text(encoding="utf-8").splitlines()
    record_count = sum(len(json.loads(line)) for line in lines)

    assert len(_read_rows(GOLDEN_DB)) == record_count


def test_skips_old_format_lines(tmp_path):
    # data.jsonl starts with lines from before GameRecord:
    # one {timestamp, url, data} object per feed
    old_line = {
        "timestamp": 1796512097.465828,
        "url": "https://itch.io/games.xml",
        "data": {"rss": {"channel": {"title": "Top games - itch.io",
                                     "item": [{"title": "Old Game"}]}}},
    }
    source = tmp_path / "data.jsonl"
    source.write_text(json.dumps(old_line) + "\n"
                      + SOURCE_RECORDS.read_text(encoding="utf-8"),
                      encoding="utf-8")

    write_to_sqlite(source, tmp_path / "data.db")

    assert _read_rows(tmp_path / "data.db") == _read_rows(GOLDEN_DB)
