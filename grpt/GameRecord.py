from typing import NotRequired, Optional, TypedDict


class GameRecord(TypedDict):
    timestamp_retrieved: Optional[str]
    id: Optional[int]  # must hash reproducably across runs
    slug: Optional[str]  # "<dev>/<name>" from url
    rank: Optional[int]  # position on its page of the feed
    link: Optional[str]
    developer: Optional[str]
    name: Optional[str]
    description: Optional[str]
    tags: list[str]
    full_price_cents: Optional[int]
    currency: Optional[str]
    discount_percent: int
    is_free: Optional[bool]
    platforms: list[str]
    publish_date: Optional[str]
    last_updated_date: Optional[str]
    feed: NotRequired[Optional[str]]  # url path, such as "games/genre-rpg"
    page: NotRequired[Optional[int]]
    overall_rank: NotRequired[Optional[int]]  # rank across the feed's pages
    run_id: NotRequired[Optional[str]]  # shared by all feeds of one run
