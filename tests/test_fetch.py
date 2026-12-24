import pytest
import requests

from grpt import fetch as fetch_module
from grpt.fetch import FetchError, fetch

URL = "https://itch.io/games.xml"


class FakeResponse:
    def __init__(self, status, headers=None):
        self.status_code = status
        self.headers = headers or {}
        self.ok = status < 400


def fake_get(*outcomes):
    """A get() that returns or raises each outcome in turn"""
    calls = []
    queue = list(outcomes)

    def get(url, timeout):
        calls.append(url)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(*outcome)

    return get, calls


@pytest.fixture
def no_jitter(monkeypatch):
    monkeypatch.setattr(fetch_module.random, "uniform", lambda a, b: 0)


def test_ok_first_try(monkeypatch):
    get, calls = fake_get((200,))
    monkeypatch.setattr(fetch_module.requests, "get", get)
    r, attempts = fetch(URL, sleep=lambda s: None)
    assert r.status_code == 200
    assert attempts == 1
    assert calls == [URL]


def test_retries_429_using_retry_after(monkeypatch, capsys):
    get, calls = fake_get((429, {"Retry-After": "7"}), (200,))
    monkeypatch.setattr(fetch_module.requests, "get", get)
    waits = []
    r, attempts = fetch(URL, label="3/68", sleep=waits.append)
    assert attempts == 2
    assert waits == [7]
    text = capsys.readouterr().out
    assert ("WARNING [3/68] attempt 1/4 failed (HTTP 429, Retry-After 7s)"
            in text)
    assert "ok after 2 attempts" in text and URL in text


def test_retries_5xx_and_network_errors_with_backoff(monkeypatch, no_jitter):
    get, calls = fake_get(
        (503,), requests.ConnectionError("down"), requests.Timeout(), (200,)
    )
    monkeypatch.setattr(fetch_module.requests, "get", get)
    waits = []
    r, attempts = fetch(URL, sleep=waits.append)
    assert attempts == 4
    assert waits == [2, 4, 8]


def test_gives_up_after_max_attempts(monkeypatch, capsys, no_jitter):
    get, calls = fake_get((429,), (429,), (429,))
    monkeypatch.setattr(fetch_module.requests, "get", get)
    with pytest.raises(FetchError) as info:
        fetch(URL, max_attempts=3, sleep=lambda s: None)
    assert info.value.attempts == 3
    assert info.value.reason == "HTTP 429"
    assert len(calls) == 3
    out = capsys.readouterr().out
    assert "ERROR gave up after 3 attempts (last: HTTP 429)" in out


def test_does_not_retry_404(monkeypatch, capsys):
    get, calls = fake_get((404,))
    monkeypatch.setattr(fetch_module.requests, "get", get)
    with pytest.raises(FetchError) as info:
        fetch(URL, sleep=lambda s: None)
    assert info.value.attempts == 1
    assert len(calls) == 1
    assert "not retrying (HTTP 404)" in capsys.readouterr().out


def test_retry_after_is_capped(monkeypatch):
    get, calls = fake_get((429, {"Retry-After": "3600"}), (200,))
    monkeypatch.setattr(fetch_module.requests, "get", get)
    waits = []
    fetch(URL, sleep=waits.append)
    assert waits == [fetch_module.BACKOFF_MAX]


def test_retry_after_http_date():
    assert fetch_module._retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0
    assert fetch_module._retry_after("soon") is None
