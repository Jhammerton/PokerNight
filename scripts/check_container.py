"""Smoke-test a disposable PokerNight container with its own test database."""

import json
import re
import sys
from http.client import HTTPConnection
from time import monotonic, sleep


def fetch(path, cookie="", data=None):
    headers = {}
    if path.startswith("/api/"):
        headers = {"X-PokerNight": "1", "Content-Type": "application/json", "Cookie": cookie}
    conn = HTTPConnection("127.0.0.1", 18144, timeout=10)
    try:
        conn.request("POST" if data else "GET", path, json.dumps(data) if data else None, headers)
        response = conn.getresponse()
        body = response.read()
        assert response.status == 200, (path, response.status)
        return response, body
    finally:
        conn.close()


def ready():
    deadline = monotonic() + 60
    while True:
        try:
            fetch("/healthz")
            return
        except (OSError, AssertionError):
            if monotonic() >= deadline:
                raise
            sleep(1)


def smoke():
    ready()
    _, html = fetch("/")
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html.decode())
    assert any(asset.endswith(".js") for asset in assets)
    for asset in assets:
        assert fetch(asset)[1]
    assert fetch("/sample-cards.jpg")[1].startswith(b"\xff\xd8")
    response, _ = fetch("/api/tables")
    header = response.getheader("Set-Cookie")
    assert all(flag in header.lower() for flag in ("secure", "httponly", "samesite=strict"))
    cookie = header.split(";", 1)[0]
    opening = {"command": "open", "opponent": "adaptive"}
    initial = json.loads(fetch("/api/practice", cookie, opening)[1])
    assert initial["hands"] == 0
    end = json.loads(
        fetch(
            "/api/practice",
            cookie,
            dict(opening, command="raise_to", target=40, revision=initial["revision"]),
        )[1]
    )
    assert end["hands"] == 1
    review = json.loads(fetch("/api/reviews", cookie, {"record": end["record"]})[1])
    assert review["analysis"]["net"] == end["net"]
    assert len(json.loads(fetch("/api/analytics", cookie)[1])["results"]) == 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--ready"]:
        ready()
    else:
        smoke()
