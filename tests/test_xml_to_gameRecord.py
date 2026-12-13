import json
from pathlib import Path

from gameReport.parse_xml import parse_xml_to_gameRecord

FIXTURES = Path(__file__).parent / "fixtures"
DATA_SOURCE = FIXTURES / "raw_xml.xml"
JSONL_SOURCE = FIXTURES / "parsed_xml.jsonl"
TIMESTAMP = "2026-12-13T00:00:00+00:00"


def test_sample_feed_matches_fixture():
    xml = DATA_SOURCE.read_bytes()
    lines = JSONL_SOURCE.read_text(encoding="utf-8").splitlines()
    expected = [json.loads(line) for line in lines]

    assert parse_xml_to_gameRecord(xml, TIMESTAMP) == expected
