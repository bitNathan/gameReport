import json
from pathlib import Path

import pytest

from gameReport.parse_xml import parse_xml_to_gameRecord

FIXTURES = Path(__file__).parent / "fixtures"
# real itch feeds trimmed to a few items each, with their real fetch times
FEEDS = json.loads((FIXTURES / "feeds.json").read_text(encoding="utf-8"))
# one line per feed, in FEEDS order, as gameReport.__main__ writes data.jsonl
JSONL_SOURCE = FIXTURES / "parsed_xml.jsonl"


def _expected_lines():
    lines = JSONL_SOURCE.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_one_jsonl_line_per_feed():
    assert len(_expected_lines()) == len(FEEDS)


@pytest.mark.parametrize(
    "index, feed", list(enumerate(FEEDS)), ids=[feed["file"] for feed in FEEDS]
)
def test_feed_matches_fixture(index, feed):
    xml = (FIXTURES / feed["file"]).read_bytes()

    records = parse_xml_to_gameRecord(xml, feed["timestamp_retrieved"])

    assert records == _expected_lines()[index]
