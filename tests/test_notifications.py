import json
import os
import time
import uuid

import pytest
import requests
from dotenv import load_dotenv

from grpt import ntfy as ntfy_module
from grpt.ntfy import ntfy

POLL_TIMEOUT = 15  # max timeout
POLL_INTERVAL = 1


class FakeResponse:
    def raise_for_status(self):
        pass


def test_ntfy_posts_message(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(ntfy_module.requests, "post", fake_post)

    ntfy("some-topic", "hello")

    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "https://ntfy.sh/some-topic"
    # subset check, so extra kwargs (e.g. priority / tags headers) are allowed
    assert {"data": "hello", "timeout": 10}.items() <= kwargs.items()


@pytest.fixture
def ntfy_name():
    # ntfy topic is kept in .env so it isn't committed
    load_dotenv()
    name = os.getenv("NTFY_NAME")
    if not name:
        pytest.skip("NTFY_NAME not set in .env")
    return name


def poll_messages(topic, since):
    r = requests.get(
        f"https://ntfy.sh/{topic}/json",
        params={"poll": "1", "since": str(since)},
        timeout=10,
    )
    r.raise_for_status()
    return [json.loads(line) for line in r.text.splitlines() if line]


@pytest.mark.e2e
def test_notification_received(ntfy_name):
    since = int(time.time()) - 5
    message = f"grpt test notification {uuid.uuid4()}"
    ntfy(
        ntfy_name,
        message,
        tags=["test_tube"],
        priority="min"
    )

    deadline = time.monotonic() + POLL_TIMEOUT
    while True:
        messages = poll_messages(ntfy_name, since)
        if any(m.get("message") == message for m in messages):
            return
        if time.monotonic() > deadline:
            pytest.fail(
                f"notification not returned by ntfy within {POLL_TIMEOUT}s"
            )
        time.sleep(POLL_INTERVAL)
