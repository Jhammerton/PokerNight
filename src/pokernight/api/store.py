"""PostgreSQL transaction boundaries for one shared table."""

import secrets
from datetime import datetime
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import Field

from pokernight.sessions.ledger import (
    Admission,
    Blinds,
    Chips,
    Close,
    Command,
    Ledger,
    Name,
    Player,
    Strict,
    Undo,
    apply,
    display_amount,
)


class Create(Strict):
    key: UUID
    title: Name
    name: Name
    usd: bool = Field(default=False, strict=True)
    buy_in: Chips
    blinds: Blinds


class Join(Strict):
    code: str = Field(pattern="^[A-Za-z0-9]{6}$")
    name: Name


class TableInfo(Strict):
    id: UUID
    title: str
    role: Literal["host", "player", "pending", "rejected"]
    created: datetime
    closed: datetime | None


class Requester(Strict):
    id: UUID
    name: str


class Event(Strict):
    revision: int
    recorded: datetime
    summary: str


class Snapshot(TableInfo):
    revision: int
    me: UUID
    code: str | None
    ledger: Ledger | None
    usd: bool
    buy_in: int | None
    requests: list[Requester]
    activity: list[Event]


def connect(url: str):
    return psycopg.connect(url, row_factory=dict_row, connect_timeout=5)


def migrate(url: str):
    with connect(url) as db:
        db.execute("SELECT pg_advisory_xact_lock(3847411)")
        db.execute("CREATE TABLE IF NOT EXISTS poker_migrations (version text PRIMARY KEY)")
        for path in sorted(Path(__file__).parent.glob("[0-9]*.sql")):
            row = db.execute(
                "INSERT INTO poker_migrations VALUES (%s) ON CONFLICT DO NOTHING RETURNING version",
                (path.name,),
            ).fetchone()
            if row:
                db.execute(path.read_text(encoding="utf-8"))


def list_tables(db, device):
    return db.execute(
        """
        SELECT s.id,s.title,m.role,s.created,s.closed
        FROM sessions s JOIN memberships m ON s.id=m.session_id
        WHERE m.device=%s AND m.role!='rejected' ORDER BY s.created DESC
        """,
        (device,),
    ).fetchall()


def create(db, device, form: Create):
    player = Player(id=uuid4(), name=form.name, stack=form.buy_in, bought=form.buy_in)
    state = Ledger(blinds=form.blinds, players=[player])
    initial = form.model_dump(mode="json", exclude_defaults=True)
    for _ in range(5):
        code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
        session_id = uuid4()
        row = db.execute(
            """
            INSERT INTO sessions (id,code,title,creator,create_key,initial,state)
            VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id
            """,
            (
                session_id,
                code,
                form.title,
                device,
                form.key,
                Jsonb(initial),
                Jsonb(state.model_dump(mode="json")),
            ),
        ).fetchone()
        if row:
            db.execute(
                "INSERT INTO memberships VALUES (%s,%s,%s,%s,'host')",
                (session_id, device, player.id, player.name),
            )
            return session_id
        old = db.execute(
            "SELECT id,initial FROM sessions WHERE creator=%s AND create_key=%s", (device, form.key)
        ).fetchone()
        if old:
            if old["initial"] != initial:
                raise HTTPException(409, "Request key already used")
            return old["id"]
    raise HTTPException(503, "Could not allocate a join code")


def check_rate(url, address):
    # Count invalid codes as well, independently of the joining transaction.
    with connect(url) as db:
        row = db.execute(
            """
            INSERT INTO join_attempts VALUES (%s,date_trunc('minute',now()),1)
            ON CONFLICT (address) DO UPDATE SET bucket=excluded.bucket,
                attempts=CASE WHEN join_attempts.bucket=excluded.bucket
                     THEN join_attempts.attempts+1 ELSE 1 END RETURNING attempts
        """,
            (address,),
        ).fetchone()
    if row["attempts"] > 30:
        raise HTTPException(429, "Too many attempts. Try again in a minute.")


def join(db, device, form: Join):
    row = db.execute(
        "SELECT id FROM sessions WHERE code=%s AND closed IS NULL FOR UPDATE",
        (form.code.strip().upper(),),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Check the code or ask the host if the table is open.")
    sid = row["id"]
    members = db.execute(
        "SELECT name,device,role FROM memberships WHERE session_id=%s", (sid,)
    ).fetchall()
    if any(m["device"] == device for m in members):
        return sid
    if any(
        m["role"] != "rejected" and m["name"].casefold() == form.name.casefold() for m in members
    ):
        raise HTTPException(409, "That player name is taken")
    if sum(m["role"] == "pending" for m in members) >= 18:
        raise HTTPException(409, "The waiting list is full")
    db.execute(
        "INSERT INTO memberships VALUES (%s,%s,%s,%s,'pending')", (sid, device, uuid4(), form.name)
    )
    return sid


def _row(db, sid, device, *, editing=False):
    lock = " FOR UPDATE OF s" if editing else " FOR SHARE OF s"
    row = db.execute(
        """
        SELECT s.*, m.role, m.id AS me FROM sessions s JOIN memberships m
        ON s.id=m.session_id WHERE s.id=%s AND m.device=%s
        """
        + lock,
        (sid, device),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Table unavailable on this device")
    return row


def snapshot(db, sid, device):
    row = _row(db, sid, device)
    host = row["role"] == "host"
    seated = row["role"] in ("host", "player")
    requests = []
    if host and not row["closed"]:
        requests = db.execute(
            "SELECT id,name FROM memberships WHERE session_id=%s AND role='pending' ORDER BY name",
            (sid,),
        ).fetchall()
    events = []
    if seated:
        events = db.execute(
            "SELECT revision,recorded,summary FROM ledger_events "
            "WHERE session_id=%s ORDER BY revision DESC LIMIT 40",
            (sid,),
        ).fetchall()
    return Snapshot(
        **{k: row[k] for k in ("id", "title", "created", "closed", "revision", "role", "me")},
        code=row["code"] if host and not row["closed"] else None,
        usd=row["initial"].get("usd", False) if seated else False,
        buy_in=row["initial"]["buy_in"] if seated else None,
        ledger=row["state"] if seated else None,
        requests=requests,
        activity=events,
    )


def _admit(db, row, state, op):
    member = db.execute(
        "SELECT name FROM memberships WHERE session_id=%s AND id=%s AND role='pending'",
        (row["id"], op.player),
    ).fetchone()
    if not member:
        raise HTTPException(409, "This request is no longer pending")
    approve = op.kind == "approve"
    if approve and len(state.players) >= 9:
        raise HTTPException(409, "Table capacity is nine seats")
    db.execute(
        "UPDATE memberships SET role=%s WHERE id=%s",
        ("player" if approve else "rejected", op.player),
    )
    if not approve:
        return "Seat request declined"
    amount = row["initial"]["buy_in"]
    state.players.append(Player(id=op.player, name=member["name"], stack=amount, bought=amount))
    state.last_edit = None
    buy_in = display_amount(amount, row["initial"].get("usd", False))
    return f"{member['name']} joined with {buy_in}"


def command(db, sid, device, form: Command):
    row = _row(db, sid, device, editing=True)
    if row["role"] != "host":
        raise HTTPException(403, "Only the host can change this table")
    op = form.operation
    payload = op.model_dump(mode="json")
    existing = db.execute(
        "SELECT operation FROM ledger_events WHERE session_id=%s AND command_id=%s", (sid, form.key)
    ).fetchone()
    if existing:
        if existing["operation"] != payload:
            raise HTTPException(409, "Request key already used")
        return
    if row["closed"] or row["revision"] != form.expected:
        raise HTTPException(409, "Table changed. Review the latest balances and try again.")
    state = Ledger.model_validate(row["state"])
    revision = row["revision"] + 1
    if isinstance(op, Admission):
        summary = _admit(db, row, state, op)
    elif isinstance(op, Undo):
        if state.last_edit != op.target:
            raise HTTPException(409, "Only the latest chip or blind edit can be reversed")
        prior = db.execute(
            "SELECT previous_state,summary FROM ledger_events WHERE session_id=%s AND revision=%s",
            (sid, op.target),
        ).fetchone()
        state = Ledger.model_validate(prior["previous_state"])
        summary = f"Reversed #{op.target} · {prior['summary']}"
    else:
        state, summary = apply(state, op, revision, usd=row["initial"].get("usd", False))
    state.check()
    db.execute(
        "INSERT INTO ledger_events "
        "(session_id,revision,command_id,operation,previous_state,summary) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (sid, revision, form.key, Jsonb(payload), Jsonb(row["state"]), summary),
    )
    if isinstance(op, Close):
        db.execute(
            "UPDATE memberships SET role='rejected' WHERE session_id=%s AND role='pending'", (sid,)
        )
    db.execute(
        "UPDATE sessions SET state=%s,revision=%s,"
        "closed=CASE WHEN %s THEN now() ELSE NULL END WHERE id=%s",
        (Jsonb(state.model_dump(mode="json")), revision, isinstance(op, Close), sid),
    )
