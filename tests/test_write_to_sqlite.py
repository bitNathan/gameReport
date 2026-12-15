import json
import sqlite3
from pathlib import Path

from gameReport.write_to_sqlite import write_to_sqlite

FIXTURES = Path(__file__).parent / "fixtures"
SOURCE_RECORDS = FIXTURES / "parsed_xml.jsonl"
# made from SOURCE_RECORDS by write_to_sqlite; see scripts/read_golden_db.py
GOLDEN_DB = FIXTURES / "parsed_xml.db"


def _read_rows(db_path):
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro",
                          uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM game_records ORDER BY rank")
    records = [dict(row) for row in rows]
    con.close()
    return records


def test_rows_match_golden_db(tmp_path):
    lines = SOURCE_RECORDS.read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    # one feed per line, as gameReport.__main__ writes it
    source = tmp_path / "data.jsonl"
    source.write_text(json.dumps(records, ensure_ascii=False) + "\n",
                      encoding="utf-8")

    write_to_sqlite(source, tmp_path / "data.db")

    rows = _read_rows(tmp_path / "data.db")
    golden = _read_rows(GOLDEN_DB)
    assert len(rows) == len(golden)
    for row, expected in zip(rows, golden):
        assert row == expected, f"rank {expected['rank']}"
