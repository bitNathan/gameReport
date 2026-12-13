import hashlib
import html
import re
import xml.etree.ElementTree as ET
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import Optional
from urllib.parse import urlparse

from gameReport.GameRecord import GameRecord

# a "[...]" component of a title, with the space before it
BRACKETS = re.compile(r"\s*\[([^\]]*)\]")


def new_game_record() -> GameRecord:
    return {
        "timestamp_retrieved": None,
        "id": None,
        "slug": None,
        "rank": None,
        "link": None,
        "developer": None,
        "name": None,
        "description": None,
        "tags": [],
        "full_price_cents": None,
        "currency": None,
        "discount_percent": 0,
        "is_free": None,
        "platforms": [],
        "publish_date": None,
        "last_updated_date": None,
    }


def parse_xml_to_gameRecord(
    xml: bytes, timestamp_retrieved: Optional[str] = None
) -> list[GameRecord]:
    """Parses xml feed from itch
    returns a list of GameRecord items from that feed, in feed order
    """
    items = ET.fromstring(xml).findall("./channel/item")
    return [
        _item_to_record(item, rank, timestamp_retrieved)
        for rank, item in enumerate(items, start=1)
    ]


def _item_to_record(
    item: ET.Element, rank: int, timestamp_retrieved: Optional[str]
) -> GameRecord:
    record = new_game_record()
    record["timestamp_retrieved"] = timestamp_retrieved
    record["rank"] = rank

    link = item.findtext("link")
    if link:
        url = urlparse(link)
        developer = url.netloc.split(".")[0]
        slug = f"{developer}/{url.path.strip('/')}"
        record["link"] = link
        record["developer"] = developer
        record["slug"] = slug
        record["id"] = _stable_id(slug)

    record["tags"] = BRACKETS.findall(item.findtext("title", ""))
    name = BRACKETS.sub("", item.findtext("plainTitle", "")).strip()
    record["name"] = name or None

    description = item.findtext("description", "")
    description = re.sub(r"<img\b[^>]*>", "", description)
    record["description"] = html.unescape(description).strip() or None

    price = _to_cents(item.findtext("price"))
    full_price = _to_cents(item.findtext("fullPrice"))
    record["full_price_cents"] = price if full_price is None else full_price
    record["currency"] = item.findtext("currency")
    record["discount_percent"] = int(item.findtext("discountpercent", "0"))
    record["is_free"] = None if price is None else price == 0

    record["platforms"] = [p.tag for p in item.findall("./platforms/*")]
    record["publish_date"] = _to_iso(item.findtext("pubDate"))
    record["last_updated_date"] = _to_iso(item.findtext("updateDate"))
    return record


def _stable_id(slug: str) -> int:
    """63 bit hash of the slug, so it fits a signed SQLite INTEGER"""
    digest = hashlib.sha256(slug.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") >> 1


def _to_cents(price: Optional[str]) -> Optional[int]:
    """Converts a price such as "$1,234.50" to cents"""
    if not price:
        return None
    return round(float(re.sub(r"[^\d.]", "", price)) * 100)


def _to_iso(date: Optional[str]) -> Optional[str]:
    """Converts an RSS date to ISO 8601 in UTC"""
    if not date:
        return None
    return parsedate_to_datetime(date).astimezone(timezone.utc).isoformat()
