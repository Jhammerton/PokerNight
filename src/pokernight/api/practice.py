"""One resumable simulation per device and opponent."""

from dataclasses import asdict
from secrets import SystemRandom
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import Field

from pokernight.engine import (
    FULL_DECK,
    Action,
    Hand,
    IllegalAction,
    Move,
    Table,
    evaluate,
    parse_cards,
    replay,
)
from pokernight.review.analysis import Chips, History, Input
from pokernight.review.export import export_hand
from pokernight.review.policy import probabilities
from pokernight.training.adaptive import Profile, adaptive
from pokernight.training.agents import BASELINES

from .analytics import record_result
from .store import connect

Opponent = Literal["adaptive", "self_play", "random", "rule_based", "check_call"]
RNG = SystemRandom()


class PracticeCommand(Input):
    opponent: Opponent
    command: Literal["open", "next", "fold", "call", "check", "raise_to"]
    revision: int | None = Field(default=None, ge=0, strict=True)
    target: Chips | None = None


class PracticeState(Input):
    opponent: Opponent
    revision: int
    hands: int
    wins: int
    net: int
    button: int
    street: str
    stacks: list[int]
    bets: list[int]
    pot: int
    cards: list[str]
    board: list[str]
    events: list[str]
    cost: int | None
    minimum: int | None
    maximum: int | None
    result: str | None
    record: History | None
    profile: Profile | None


def deal():
    return " ".join(map(str, RNG.sample(FULL_DECK, 52)))


def play_action(hand: Hand, action: Action, events: list) -> Hand:
    updated = hand.apply(action)
    who = "You" if action.seat == 0 else "Bot"
    label = action.move.value.replace("_", " ")
    text = f"{hand.street.name.title()} · {who} · {label}"
    if action.move in (Move.RAISE_TO, Move.CALL):
        text += f" {action.target or hand.legal.call_amount}"
    events.append({**asdict(action), "text": text})
    return updated


def play_bot(hand: Hand, opponent: Opponent, events: list, profile: Profile) -> Hand:
    while hand.actor == 1:
        view = hand.observe(1)
        if opponent == "adaptive":
            action = adaptive(view, RNG, profile)
        elif opponent == "self_play":
            actions, weights = zip(*probabilities(view), strict=True)
            action = RNG.choices(actions, weights)[0]
        else:
            action = BASELINES[opponent](view, RNG)
        hand = play_action(hand, action, events)
    return hand


def snapshot(row, hand: Hand) -> PracticeState:
    legal = hand.legal
    result = record = None
    pot = sum(hand.committed)
    if hand.result:
        pot = sum(hand.result.winnings)
        outcome = hand.stacks[0] - hand.table.stacks[0]
        if hand.folded:
            reason = "You folded" if 0 in hand.folded else "Opponent folded"
        else:
            winner = int(outcome < 0)
            category = evaluate(hand.hole_cards(winner) + hand.board).category
            name = category.name.replace("_", " ").title()
            winner_label = "You win" if outcome > 0 else "Bot wins" if outcome < 0 else "Split"
            reason = f"{winner_label} · {name}"
        result = f"{reason} · {outcome:+d} chips"
        title = f"{row['opponent'].replace('_', ' ').title()} · Hand {row['hands']}"
        record = History.model_validate(export_hand(hand, 0, title))
    return PracticeState(
        opponent=row["opponent"],
        revision=row["revision"],
        hands=row["hands"],
        wins=row["wins"],
        net=row["net"],
        button=hand.table.button,
        street=hand.street.name.title(),
        stacks=list(hand.stacks),
        bets=list(hand.bets),
        pot=pot,
        cards=list(map(str, hand.hole_cards(0))),
        board=list(map(str, hand.board)),
        events=[entry["text"] for entry in row["actions"]],
        cost=legal.call_amount if legal else None,
        minimum=legal.min_raise_to if legal else None,
        maximum=legal.max_raise_to if legal else None,
        result=result,
        record=record,
        profile=Profile(**row["profile"]) if row["opponent"] == "adaptive" else None,
    )


def practice_routes(url, identity):
    router = APIRouter()

    @router.post("/api/practice")
    def practice(form: PracticeCommand, request: Request) -> PracticeState:
        key = (identity(request), form.opponent)
        if form.target is not None and form.command != "raise_to":
            raise HTTPException(422, "Only raises accept a target")
        with connect(url) as db:
            if form.command == "open":
                db.execute(
                    "INSERT INTO practice(owner,opponent,deck) VALUES (%s,%s,%s) "
                    "ON CONFLICT DO NOTHING",
                    (*key, deal()),
                )
            row = db.execute(
                "SELECT * FROM practice WHERE owner=%s AND opponent=%s FOR UPDATE", key
            ).fetchone()
            if not row or (form.command != "open" and row["revision"] != form.revision):
                raise HTTPException(409, "This hand changed. Resume the latest hand.")
            actions = [Action(a["seat"], Move(a["move"]), a["target"]) for a in row["actions"]]
            hand = replay(Table((40, 40), button=row["button"]), parse_cards(row["deck"]), actions)
            if form.command == "open":
                return snapshot(row, hand)
            if form.command == "next":
                if not hand.result:
                    raise HTTPException(422, "Finish this hand first")
                row.update(deck=deal(), button=1 - row["button"], actions=[])
                hand = replay(Table((40, 40), button=row["button"]), parse_cards(row["deck"]), [])
            else:
                try:
                    hand = play_action(
                        hand, Action(0, Move(form.command), form.target), row["actions"]
                    )
                except IllegalAction as exc:
                    raise HTTPException(422, str(exc)) from exc
            profile = Profile(**row["profile"])
            hand = play_bot(hand, form.opponent, row["actions"], profile)
            if hand.result:
                if form.opponent == "adaptive":
                    profile = profile.update(hand.history, rival=0)
                gain = hand.stacks[0] - 40
                row["net"] += gain
                row["hands"] += 1
                row["wins"] += int(gain > 0)
                record_result(db, row, hand)
            row["revision"] += 1
            row["profile"] = asdict(profile)
            db.execute(
                """
                UPDATE practice SET profile=%(profile)s,
                deck=%(deck)s,button=%(button)s,actions=%(actions)s,
                revision=%(revision)s,hands=%(hands)s,wins=%(wins)s,net=%(net)s
                WHERE owner=%(owner)s AND opponent=%(opponent)s
                """,
                {**row, "actions": Jsonb(row["actions"]), "profile": Jsonb(row["profile"])},
            )
            return snapshot(row, hand)

    return router
