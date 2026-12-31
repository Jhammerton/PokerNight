import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

psycopg = pytest.importorskip("psycopg")
pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from pokernight.api.main import create_app  # noqa: E402
from pokernight.api.store import migrate  # noqa: E402

URL = os.environ.get("POKERNIGHT_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Requires isolated PostgreSQL test database")


@pytest.fixture
def database_url():
    schema = f"test_{uuid4().hex}"
    with psycopg.connect(URL, autocommit=True) as db:
        db.execute(f"CREATE SCHEMA {schema}")
        try:
            url = psycopg.conninfo.make_conninfo(URL, options=f"-c search_path={schema}")
            migrate(url)
            migrate(url)
            yield url
        finally:
            db.execute(f"DROP SCHEMA {schema} CASCADE")


@pytest.fixture
def app(database_url):
    return create_app(database_url)


def client(app):
    phone = TestClient(app, headers={"X-PokerNight": "1"})
    connected = phone.get("/api/tables")
    assert connected.status_code == 200
    assert "HttpOnly" in connected.headers["set-cookie"]
    return phone


def test_deployment_readiness_and_secure_cookie(database_url, tmp_path, monkeypatch):
    monkeypatch.setenv("POKERNIGHT_WEB_DIR", str(tmp_path))
    monkeypatch.setenv("POKERNIGHT_SECURE_COOKIES", "1")
    deployed = TestClient(create_app(database_url), headers={"X-PokerNight": "1"})
    assert deployed.get("/healthz").status_code == 503
    (tmp_path / "index.html").write_text("ready", encoding="utf8")
    assert deployed.get("/healthz").status_code == 200
    assert "Secure" in deployed.get("/api/tables").headers["set-cookie"]
    broken = TestClient(create_app("invalid-connection-string"))
    unavailable = broken.get("/healthz")
    assert unavailable.status_code == 503 and not unavailable.content


def create(host, *, usd=False):
    data = {
        "title": "Friday",
        "name": "Alex",
        "buy_in": 200,
        "blinds": {"small": 1, "big": 2},
        "key": str(uuid4()),
    }
    if usd:
        data.update(usd=True, buy_in=10)
    response = host.post("/api/tables", json=data)
    assert response.status_code == 200, response.text
    assert host.post("/api/tables", json=data).json() == response.json()
    return response.json()


def endpoint(table):
    return "/api/tables/" + table["id"]


def issue(phone, table, kind, key=None, status=200, **kwargs):
    r = phone.post(
        endpoint(table) + "/events",
        json={
            "key": key or str(uuid4()),
            "expected": table["revision"],
            "operation": {"kind": kind, **kwargs},
        },
    )
    assert r.status_code == status, r.text
    if status == 200:
        ledger = r.json()["ledger"]
        assert (
            sum(p["bought"] - p["stack"] - p["cashed"] for p in ledger["players"]) == ledger["pot"]
        )
    return r.json()


def request_seat(phone, table, name="Sam"):
    r = phone.post("/api/join", json={"code": table["code"].lower(), "name": name})
    assert r.status_code == 200, r.text
    return r.json()


def test_cents_are_shared_and_kept_separate_from_chip_sessions(app):
    host, guest = client(app), client(app)
    issue(host, create(host), "close")
    table = create(host, usd=True)
    a, b = table["me"], request_seat(guest, table)["me"]
    table = issue(host, table, "approve", player=b)
    assert guest.get(endpoint(table)).json()["usd"] is True
    assert table["activity"][0]["summary"] == "Sam joined with $0.10"
    issue(host, table, "buy", player=a, amount=0.5, status=422)
    table = issue(host, table, "contribute", player=a, amount=4)
    table = issue(host, table, "contribute", player=b, amount=3)
    shares = [{"player": a, "amount": 2}, {"player": b, "amount": 5}]
    table = issue(host, table, "award", shares=shares)
    assert "Alex +$0.02, Sam +$0.05" in table["activity"][0]["summary"]
    issue(host, table, "close")
    chips, cash = host.get("/api/analytics").json()["nights"]
    assert not chips["usd"] and cash["usd"]
    assert cash["bought"] == 10 and cash["cashed"] == 8


def test_authorization_pending_reject_and_strategy_boundary(app):
    host, guest, other = [client(app) for _ in range(3)]
    table = create(host)
    assert other.get(endpoint(table)).status_code == 404
    assert TestClient(app).get("/api/tables").status_code == 403
    pending = request_seat(guest, table)
    assert pending["ledger"] is None and pending["code"] is None and pending["activity"] == []
    assert request_seat(guest, table) == pending
    assert len(host.get(endpoint(table)).json()["requests"]) == 1
    issue(guest, table, "close", status=403)
    table = issue(host, table, "reject", player=pending["me"])
    assert guest.get(endpoint(table)).json()["role"] == "rejected"
    assert other.post("/api/join", json={"code": table["code"], "name": "ALEX"}).status_code == 409
    issue(host, table, "equity", status=422)
    issue(host, table, "buy", player=table["me"], amount=5, cards="As Kd", status=422)
    injected = {"opponent": "random", "command": "open", "session_id": table["id"]}
    assert host.post("/api/practice", json=injected).status_code == 422
    assert {p for p in app.openapi()["paths"] if not p.startswith("/api/reviews")} == {
        "/api/analytics",
        "/api/practice",
        "/api/tables",
        "/api/join",
        "/api/tables/{sid}",
        "/api/tables/{sid}/events",
    }


def test_full_lifecycle_reconnect_and_history(app):
    host, guest = client(app), client(app)
    table = create(host)
    a = table["me"]
    b = request_seat(guest, table)["me"]
    table = issue(host, table, "approve", player=b)
    assert guest.get(endpoint(table)).json()["role"] == "player"
    issue(guest, table, "buy", player=b, amount=1, status=403)
    table = issue(host, table, "buy", player=b, amount=50)
    table = issue(host, table, "blinds", blinds={"small": 5, "big": 10})
    table = issue(host, table, "contribute", player=a, amount=40)
    table = issue(host, table, "contribute", player=b, amount=20)
    issue(host, table, "close", status=422)
    issue(host, table, "award", shares=[{"player": a, "amount": 61}], status=422)
    issue(host, table, "award", shares=[{"player": a, "amount": 30}] * 2, status=422)
    table = issue(host, table, "award", shares=[{"player": a, "amount": 60}])
    issue(host, table, "undo", target=table["revision"] - 1, status=409)
    table = issue(host, table, "undo", target=table["revision"])
    assert table["ledger"]["hands"] == 0 and table["ledger"]["pot"] == 60
    table = issue(
        host, table, "award", shares=[{"player": a, "amount": 25}, {"player": b, "amount": 35}]
    )
    table = issue(host, table, "cash", player=a, amount=10)
    key = str(uuid4())
    before = table
    assert host.get("/api/analytics").json()["nights"] == []
    table = issue(host, table, "close", key=key)
    assert issue(host, before, "close", key=key) == table
    assert table["closed"] and table["code"] is None
    issue(host, table, "buy", player=a, amount=40, status=409)
    reconnect = TestClient(app, headers={"X-PokerNight": "1"}, cookies=guest.cookies)
    assert reconnect.get("/api/tables").json()[0]["closed"]
    ledger = reconnect.get(endpoint(table)).json()["ledger"]
    assert ledger["hands"] == 1 and ledger["volume"] == 60
    assert [p["cashed"] for p in ledger["players"]] == [185, 265]
    assert all(p["stack"] == 0 and p["wins"] == 1 for p in ledger["players"])
    for phone, net in [(host, -15), (guest, 15)]:
        (night,) = phone.get("/api/analytics").json()["nights"]
        assert night["cashed"] - night["bought"] == net
        assert night["wins"] == 1
    assert client(app).get("/api/analytics").json()["nights"] == []


def test_concurrent_edits_and_idempotency(app):
    host = client(app)
    table = create(host)

    def send(key):
        with TestClient(app, headers={"X-PokerNight": "1"}, cookies=host.cookies) as c:
            return c.post(
                endpoint(table) + "/events",
                json={
                    "key": key,
                    "expected": table["revision"],
                    "operation": {"kind": "buy", "player": table["me"], "amount": 25},
                },
            ).status_code

    key = str(uuid4())
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(send, [key, key])) == [200, 200]
        table = host.get(endpoint(table)).json()
        assert table["revision"] == 1
        issue(host, table, "cash", player=table["me"], amount=25, key=key, status=409)
        assert sorted(pool.map(send, [str(uuid4()), str(uuid4())])) == [200, 409]
    current = host.get(endpoint(table)).json()
    assert current["ledger"]["players"][0]["stack"] == 250 and current["revision"] == 2
    assert len(current["activity"]) == 2


def test_invalid_input_rolls_back_and_join_limit(app):
    host = client(app)
    table = create(host)
    for amount in (-1, 0, 1.5, True, 201):
        issue(host, table, "cash", amount=amount, player=table["me"], status=422)
    issue(host, table, "buy", amount=50, player=str(uuid4()), status=422)
    issue(host, table, "blinds", blinds={"small": 5, "big": 3}, status=422)
    assert host.get(endpoint(table)).json() == table
    # Boundaries of a fixed minute may occur mid-test.
    statuses = []
    for _ in range(62):
        status = host.post("/api/join", json={"code": "XXXXXX", "name": "Sam"}).status_code
        statuses.append(status)
        if status == 429:
            break
    assert statuses[0] == 404 and statuses[-1] == 429


def test_private_review_requires_verified_closed_session(app):
    import json
    from pathlib import Path

    host, outsider = client(app), client(app)
    table = create(host)
    record = json.loads(Path("web/public/example-hand.json").read_text())
    body = {"record": record, "session_id": table["id"], "hand_number": 1}
    path = "/api/reviews"
    assert host.post(path, json=body).status_code == 403
    player = table["me"]
    table = issue(host, table, "contribute", player=player, amount=80)
    table = issue(host, table, "award", shares=[{"player": player, "amount": 80}])
    assert host.post(path, json=body).status_code == 403
    table = issue(host, table, "undo", target=table["revision"])
    table = issue(host, table, "award", shares=[{"player": player, "amount": 80}])
    issue(host, table, "close")
    assert outsider.post(path, json=body).status_code == 403
    assert host.post(path, json=body | {"hand_number": 2}).status_code == 403
    assert host.post(path, json={"record": record | {"actions": []}}).status_code == 422
    assert (
        host.post(
            path,
            json=body
            | {
                "record": record
                | {"actions": [{"seat": 0, "move": "fold"}], "board": "", "final_stacks": None}
            },
        ).status_code
        == 422
    )
    response = host.post(path, json=body)
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved["analysis"]["net"] == 40
    assert host.post(path, json=body).json() == saved
    assert len(host.get(path).json()) == 1 and not outsider.get(path).json()
    url = path + "/" + saved["id"]
    assert outsider.get(url).status_code == 404
    outsider.delete(url)
    assert host.get(url).json() == saved
    assert host.delete(url).status_code == 204 and host.get(path).json() == []


@pytest.mark.parametrize(
    "opponent", ["random", "check_call", "self_play", "rule_based", "adaptive"]
)
def test_practice_is_private_resumable_and_replayable(app, opponent):
    phone = client(app)
    path = "/api/practice"
    opening = {"opponent": opponent, "command": "open"}
    state = phone.post(path, json=opening).json()
    assert state["record"] is None and len(state["cards"]) == 2
    assert "deck" not in state and "holes" not in state
    raise_to = dict(opening, command="raise_to", revision=0, target=40)
    assert phone.post(path, json=dict(raise_to, target=3)).status_code == 422
    assert phone.post(path, json=opening).json() == state
    end = phone.post(path, json=raise_to).json()
    assert end["hands"] == 1 and sum(end["stacks"]) == 80
    if opponent == "adaptive":
        assert end["profile"] == {"observed": 1, "folds": 0, "raises": 1, "large": 1}
    else:
        assert end["profile"] is None
    assert end["net"] == end["stacks"][0] - 40
    assert phone.post(path, json=raise_to).status_code == 409
    assert phone.post(path, json=opening).json() == end
    report = phone.get("/api/analytics").json()
    (result,) = report["results"]
    assert result["vpip"] and result["pfr"] and result["button"]
    assert result["gain"] == end["net"] == report["totals"][0]["net"]
    assert client(app).get("/api/analytics").json()["results"] == []
    assert client(app).post(path, json=opening).json()["hands"] == 0
    assert phone.post("/api/reviews", json={"record": end["record"]}).status_code == 200
    following = phone.post(path, json=dict(opening, command="next", revision=1)).json()
    assert following["button"] == 1 and following["revision"] == 2
