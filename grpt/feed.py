from urllib.parse import parse_qs, urlparse

PAGE_SIZE = 36  # games on a full page of an itch browse feed


def feed_fields(url: str, rank: int, run_id: str) -> dict:
    """The GameRecord fields that say which list a rank belongs to

    Pages of one list share a feed name, and overall_rank continues
    across them. Ranks are only comparable within one feed.
    """
    parts = urlparse(url)
    page = int(parse_qs(parts.query).get("page", ["1"])[0])
    return {
        "feed": parts.path.strip("/").removesuffix(".xml"),
        "page": page,
        "overall_rank": (page - 1) * PAGE_SIZE + rank,
        "run_id": run_id,
    }
