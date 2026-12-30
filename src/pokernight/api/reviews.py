"""Private completed-hand records. Never return strategy on table routes."""

import hashlib
import json
from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from pokernight.review.analysis import Analysis, History, Input, analyze

from .store import connect


class Submission(Input):
    record: History
    session_id: UUID | None = None
    hand_number: int | None = Field(default=None, gt=0, le=2_147_483_647, strict=True)


class Summary(BaseModel):
    id: UUID
    title: str
    created: datetime
    session_id: UUID | None
    hand_number: int | None


class Review(Summary):
    record: History
    analysis: Analysis


def _closed_pot(db, device, table, number):
    # A closed session is immutable. A corrected award remains in the audit log.
    row = db.execute(
        """
        SELECT (e.previous_state->>'pot')::bigint AS pot
        FROM sessions s JOIN memberships m ON m.session_id=s.id
        JOIN ledger_events e ON e.session_id=s.id
        WHERE s.id=%s AND s.closed IS NOT NULL AND m.device=%s
          AND m.role IN ('host','player') AND e.operation->>'kind'='award'
          AND (e.previous_state->>'hands')::bigint+1=%s
          AND NOT EXISTS (
              SELECT 1 FROM ledger_events r WHERE r.session_id=s.id
              AND r.operation->>'kind'='undo'
              AND r.operation->>'target'=e.revision::text
          )
        """,
        (table, device, number),
    ).fetchone()
    if not row:
        raise HTTPException(403, "Select a settled hand from a finished session you joined")
    return row["pot"]


def _read(db, device, review_id):
    row = db.execute(
        """
        SELECT id,created,session_id,hand_number,record->>'title' AS title,record,analysis
        FROM hand_reviews WHERE id=%s AND owner=%s
        """,
        (review_id, device),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Review not found on this device")
    return Review(**row)


def review_routes(url, identity):
    router = APIRouter(prefix="/api/reviews")

    @router.get("")
    def library(request: Request) -> list[Summary]:
        with connect(url) as db:
            return db.execute(
                """
                SELECT id,created,session_id,hand_number,record->>'title' AS title
                FROM hand_reviews WHERE owner=%s ORDER BY created DESC
            """,
                (identity(request),),
            ).fetchall()

    @router.get("/{review_id}")
    def read_review(review_id: UUID, request: Request) -> Review:
        with connect(url) as db:
            return _read(db, identity(request), review_id)

    @router.delete("/{review_id}", status_code=204)
    def forget(review_id: UUID, request: Request) -> Response:
        with connect(url) as db:
            db.execute(
                "DELETE FROM hand_reviews WHERE id=%s AND owner=%s", (review_id, identity(request))
            )
        return Response(status_code=204)

    @router.post("")
    def submit(form: Submission, request: Request) -> Review:
        device = identity(request)
        if (form.session_id is None) != (form.hand_number is None):
            raise HTTPException(422, "Supply both session and hand number or neither")
        encoded = json.dumps(form.model_dump(mode="json"), sort_keys=True)
        fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
        with connect(url) as db:
            pot = None
            if form.session_id is not None:
                pot = _closed_pot(db, device, form.session_id, form.hand_number)
            old = db.execute(
                "SELECT id FROM hand_reviews WHERE owner=%s AND fingerprint=%s",
                (device, fingerprint),
            ).fetchone()
            if old:
                return _read(db, device, old["id"])

        # Do not hold a database transaction during simulation.
        try:
            result = analyze(form.record, recorded_pot=pot)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        with connect(url) as db:
            db.execute(
                """
                INSERT INTO hand_reviews
                    (id,owner,fingerprint,session_id,hand_number,record,analysis)
                VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (owner,fingerprint) DO NOTHING
                """,
                (
                    uuid4(),
                    device,
                    fingerprint,
                    form.session_id,
                    form.hand_number,
                    Jsonb(form.record.model_dump(mode="json")),
                    Jsonb(result.model_dump(mode="json")),
                ),
            )
            row = db.execute(
                "SELECT id FROM hand_reviews WHERE owner=%s AND fingerprint=%s",
                (device, fingerprint),
            ).fetchone()
            return _read(db, device, row["id"])

    return router
