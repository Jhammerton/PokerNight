"""Personal results from settled practice hands and closed in-person tables."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel

from pokernight.engine import Hand, Move, Street, start_hand

from .store import connect


class Totals(BaseModel):
    opponent: str
    hands: int
    wins: int
    net: int


class PracticeResult(BaseModel):
    opponent: str
    hand_number: int
    completed: datetime
    button: bool
    gain: int
    vpip: bool
    pfr: bool
    showdown: bool


class NightResult(BaseModel):
    usd: bool
    id: UUID
    title: str
    closed: datetime
    bought: int
    cashed: int
    wins: int


class Analytics(BaseModel):
    totals: list[Totals]
    results: list[PracticeResult]
    nights: list[NightResult]


def record_result(db, row, hand: Hand):
    # Replay the prefix so deals opened before this migration also work.
    state = start_hand(hand.table, deck=hand.deck)
    moves = set()
    for action in hand.history:
        if state.street != Street.PREFLOP:
            break
        if action.seat == 0:
            moves.add(action.move)
        state = state.apply(action)
    db.execute(
        """
        INSERT INTO practice_results
        (owner,opponent,hand_number,button,gain,vpip,pfr,showdown)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            row["owner"],
            row["opponent"],
            row["hands"],
            hand.table.button == 0,
            hand.stacks[0] - hand.table.stacks[0],
            bool(moves & {Move.CALL, Move.RAISE_TO}),
            Move.RAISE_TO in moves,
            not hand.folded,
        ),
    )


def analytics_routes(url, identity):
    router = APIRouter()

    @router.get("/api/analytics")
    def analytics(request: Request) -> Analytics:
        owner = identity(request)
        with connect(url) as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            totals = db.execute(
                """
                SELECT opponent,hands,wins,net FROM practice
                WHERE owner=%s AND hands>0 ORDER BY opponent
                """,
                (owner,),
            ).fetchall()
            results = db.execute(
                """
                SELECT r.opponent,r.hand_number,r.completed,r.button,r.gain,r.vpip,r.pfr,r.showdown
                FROM practice p CROSS JOIN LATERAL (
                    SELECT * FROM practice_results
                    WHERE owner=p.owner AND opponent=p.opponent
                    ORDER BY hand_number DESC LIMIT 500
                ) r WHERE p.owner=%s ORDER BY r.id
                """,
                (owner,),
            ).fetchall()
            nights = db.execute(
                """
                SELECT s.id,s.title,s.closed,COALESCE((s.initial->>'usd')::boolean,false) AS usd,
                       (player->>'bought')::int AS bought,
                       (player->>'cashed')::int AS cashed,(player->>'wins')::int AS wins
                FROM memberships m JOIN sessions s ON s.id=m.session_id
                CROSS JOIN LATERAL jsonb_array_elements(s.state->'players') player
                WHERE m.device=%s AND m.role IN ('host','player') AND s.closed IS NOT NULL
                  AND player->>'id'=m.id::text
                ORDER BY s.closed,s.id
                """,
                (owner,),
            ).fetchall()
            return Analytics(totals=totals, results=results, nights=nights)

    return router
