"""
GET a feed, retrying rate limits and passing failures, and log each attempt
"""

import random
import time
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Optional

import requests

MAX_ATTEMPTS = 4
BACKOFF_BASE = 2  # seconds, doubled after each failed attempt
BACKOFF_MAX = 60  # cap on any single wait, Retry-After included
TIMEOUT = 10

# worth trying again: rate limited, or the server had a passing problem
RETRY_STATUSES = {429, 500, 502, 503, 504}


class FetchError(Exception):
    """A request that failed for good, after every attempt it was allowed"""

    def __init__(self, url, attempts, reason):
        super().__init__(f"{reason} after {attempts} attempt(s): {url}")
        self.url = url
        self.attempts = attempts
        self.reason = reason


def fetch(
    url: str,
    session: Optional[requests.Session] = None,
    label: str = "",
    max_attempts: int = MAX_ATTEMPTS,
    sleep=time.sleep,
) -> tuple[requests.Response, int]:
    """GET url, retrying 429s, 5xx, timeouts and connection errors

    Returns (response, attempts used). Raises FetchError when a request
    fails for good: other 4xx answers right away, the rest once attempts
    run out. label (such as "3/68") prefixes each log line.
    """
    get = session.get if session else requests.get
    prefix = f"[{label}] " if label else ""
    for attempt in range(1, max_attempts + 1):
        retry_after = None
        try:
            r = get(url, timeout=TIMEOUT)
        except (requests.ConnectionError, requests.Timeout) as err:
            reason = type(err).__name__
        else:
            if r.ok:
                if attempt > 1:
                    log_line("INFO",
                             f"{prefix}ok after {attempt} attempts: {url}")
                return r, attempt
            reason = f"HTTP {r.status_code}"
            if r.status_code not in RETRY_STATUSES:
                log_line("ERROR",
                         f"{prefix}failed, not retrying ({reason}): {url}")
                raise FetchError(url, attempt, reason)
            retry_after = _retry_after(r.headers.get("Retry-After"))

        if attempt == max_attempts:
            log_line("ERROR", f"{prefix}gave up after {attempt} attempts "
                     f"(last: {reason}): {url}")
            raise FetchError(url, attempt, reason)

        wait = _backoff(attempt, retry_after)
        hint = f", Retry-After {retry_after:.0f}s" if retry_after else ""
        log_line("WARNING",
                 f"{prefix}attempt {attempt}/{max_attempts} failed "
                 f"({reason}{hint}), retrying in {wait:.1f}s: {url}")
        sleep(wait)


def log_line(level: str, message: str):
    """Prints one timestamped line; cron appends stdout to its log file"""
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {level} {message}", flush=True)


def _backoff(attempt: int, retry_after: Optional[float]) -> float:
    """Seconds to wait before the next attempt"""
    if retry_after is not None:
        return min(retry_after, BACKOFF_MAX)
    wait = BACKOFF_BASE * 2 ** (attempt - 1)
    return min(wait + random.uniform(0, 1), BACKOFF_MAX)


def _retry_after(value: Optional[str]) -> Optional[float]:
    """Reads a Retry-After header, given in seconds or as an HTTP date"""
    if not value:
        return None
    try:
        return max(float(value), 0.0)
    except ValueError:
        pass
    try:
        return max(parsedate_to_datetime(value).timestamp() - time.time(), 0.0)
    except (TypeError, ValueError):
        return None
