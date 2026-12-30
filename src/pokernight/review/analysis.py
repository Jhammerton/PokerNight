"""Validate a full history first, then analyze only the acting player's information."""

from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from pokernight.engine import (
    Action,
    Card,
    Hand,
    IllegalAction,
    Move,
    Observation,
    Table,
    parse_cards,
)
from pokernight.engine.cards import validate_cards
from pokernight.engine.hand import post_blinds
from pokernight.equity import EquityResult, Scenario, estimate, exact

from .policy import probabilities

SAMPLES = 1024
SEED = 42
Chips = Annotated[int, Field(gt=0, le=1_000_000_000, strict=True)]
Seat = Annotated[int, Field(ge=0, le=8, strict=True)]
CardText = Annotated[str, Field(max_length=40)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoggedAction(Input):
    seat: Seat
    move: Move
    target: Chips | None = None


class History(Input):
    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[^\x00-\x1f\x7f]+$"
        ),
    ]
    hero: Seat
    stacks: list[Chips] = Field(min_length=2, max_length=9)
    button: Seat
    small_blind: Chips
    big_blind: Chips
    holes: list[CardText | None] = Field(min_length=2, max_length=9)
    board: CardText
    actions: list[LoggedAction] = Field(max_length=160)
    final_stacks: list[Annotated[int, Field(ge=0, strict=True)]] | None = Field(
        default=None, max_length=9
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class RecordedHand(Hand):
    """Run the original betting state machine with partial evidence and no dummy cards."""

    shown: tuple[tuple[Card, ...], ...]
    runout: tuple[Card, ...]

    @property
    def board(self) -> tuple[Card, ...]:
        return self.runout[: (0, 3, 4, 5)[self.street]]

    def hole_cards(self, seat: int) -> tuple[Card, Card]:
        if not self.shown[seat]:
            raise ValueError("This seat's cards are unknown")
        a, b = self.shown[seat]
        return a, b

    def _finish(self) -> Self:
        count = (0, 3, 4, 5)[self.street]
        if len(self.runout) != count:
            raise ValueError(
                f"This hand ends on the {self.street.name.lower()}. "
                f"Enter exactly {count} board cards."
            )
        live = [cards for i, cards in enumerate(self.shown) if i not in self.folded]
        if len(live) > 1 and not all(live):
            # Betting is over. Settlement cannot be recovered from unseen cards.
            return replace(self, actor=None)
        return Hand._finish(self)


class Frequency(BaseModel):
    label: str
    probability: float


class Metrics(BaseModel):
    opponents: int
    equity: EquityResult
    call: int
    threshold: float | None
    checkdown_ev: float | None
    distribution: list[Frequency]


class Step(BaseModel):
    street: str
    board: list[str]
    pot: int
    seat: int
    label: str
    metrics: Metrics | None


class Analysis(BaseModel):
    steps: list[Step]
    pot: int
    final_stacks: list[int] | None
    net: int | None
    board: list[str]
    holes: list[list[str]]


def _label(action: Action) -> str:
    if action.move == Move.RAISE_TO:
        return f"Raise to {action.target:,}"
    return action.move.value.capitalize()


def _replay(record: History) -> tuple[list[RecordedHand], RecordedHand]:
    table = Table(tuple(record.stacks), record.button, record.small_blind, record.big_blind)
    if len(record.holes) != len(table.stacks) or record.hero >= len(table.stacks):
        raise ValueError("Choose one hero and enter one holding per seat")
    holes = tuple(parse_cards(text or "") for text in record.holes)
    board = parse_cards(record.board)
    if any(len(h) not in (0, 2) for h in holes) or not holes[record.hero]:
        raise ValueError("Enter both hero cards. Leave unknown opponents completely blank.")
    validate_cards(board + tuple(card for hand in holes for card in hand))
    stacks, bets, bb = post_blinds(table)
    state = RecordedHand(
        table=table,
        deck=(),
        stacks=stacks,
        bets=bets,
        committed=bets,
        last_full_raise=table.big_blind,
        shown=holes,
        runout=board,
    )._advance(bb)
    states = []
    for index, entry in enumerate(record.actions, 1):
        states.append(state)
        try:
            state = state.apply(Action(entry.seat, entry.move, entry.target))
        except IllegalAction as exc:
            if state.actor is None:
                raise ValueError(f"Action {index} is after the end of the hand") from exc
            legal = state.legal
            options = ", ".join(a.value.replace("_", " ") for a in legal.moves)
            if legal.min_raise_to is not None:
                options += f" {legal.min_raise_to}–{legal.max_raise_to}"
            raise ValueError(
                f"Action {index} on the {state.street.name.lower()} must be "
                f"seat {state.actor + 1} ({options})."
            ) from exc
    if state.actor is not None:
        raise ValueError(
            f"Hand unfinished on the {state.street.name.lower()}. "
            f"Seat {state.actor + 1} still needs to act."
        )
    if record.final_stacks is not None and (
        state.result is None or tuple(record.final_stacks) != state.stacks
    ):
        raise ValueError("Imported final stacks could not be verified against this hand")
    return states, state


def _score(view: Observation, equity: EquityResult) -> Metrics:
    legal = view.legal
    assert legal and view.seat == legal.seat
    cost = legal.call_amount
    cap = view.committed[view.seat] + cost
    matched = sum(min(n, cap) for n in view.committed) + cost
    others = [n for i, n in enumerate(view.committed) if i not in view.folded and i != view.seat]
    # With several different eligibility layers, one common equity cannot price a call.
    comparable = len(others) == 1 or all(n == cap for n in others)
    distribution = []
    if len(view.stacks) == 2:
        distribution = [
            Frequency(label=_label(action), probability=p) for action, p in probabilities(view)
        ]
    return Metrics(
        opponents=len(others),
        equity=equity,
        call=cost,
        threshold=cost / matched if cost and comparable else None,
        checkdown_ev=equity.equity * matched - cost if comparable else None,
        distribution=distribution,
    )


def analyze(record: History, *, recorded_pot: int | None = None) -> Analysis:
    states, final = _replay(record)
    # The unique unmatched excess belongs to its contributor, not the contested pot.
    top, second = sorted(final.committed, reverse=True)[:2]
    pot = sum(final.committed) - (top - second)
    if recorded_pot is not None and pot != recorded_pot:
        raise ValueError(f"Replayed pot {pot} does not match the recorded payout {recorded_pot}")

    @lru_cache(maxsize=32)
    def calculate(hero, board, count):
        scenario = Scenario(hero, board, (None,) * count)
        if scenario.outcomes <= 1000:
            return exact(scenario)
        return estimate(scenario, samples=SAMPLES, seed=SEED)

    steps = []
    for state, action in zip(states, final.history, strict=True):
        metrics = None
        if action.seat == record.hero:
            view = state.observe(record.hero)
            count = len(view.stacks) - len(view.folded) - 1
            metrics = _score(view, calculate(view.hole_cards, view.board, count))
        steps.append(
            Step(
                street=state.street.name.title(),
                board=list(map(str, state.board)),
                pot=sum(state.committed),
                seat=action.seat,
                label=_label(action),
                metrics=metrics,
            )
        )
    stacks = list(final.stacks) if final.result else None
    net = stacks[record.hero] - record.stacks[record.hero] if stacks else None
    if record.hero in final.folded:
        net = -final.committed[record.hero]
    return Analysis(
        steps=steps,
        pot=pot,
        final_stacks=stacks,
        net=net,
        board=list(map(str, final.board)),
        holes=[list(map(str, h)) for h in final.shown],
    )
