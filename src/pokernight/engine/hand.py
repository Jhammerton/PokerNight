"""Pure transitions for a single hand of table-stakes no-limit Hold'em."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from enum import IntEnum, StrEnum
from typing import Self

from .cards import Card, shuffled_deck, validate_cards
from .evaluator import evaluate
from .pots import Settlement, settle


class Street(IntEnum):
    PREFLOP = 0
    FLOP = 1
    TURN = 2
    RIVER = 3


class Move(StrEnum):
    FOLD = "fold"
    CHECK = "check"
    CALL = "call"
    RAISE_TO = "raise_to"


class IllegalAction(ValueError):
    """The action is incompatible with the current public state."""


@dataclass(frozen=True, slots=True)
class Table:
    stacks: tuple[int, ...]
    button: int = 0
    small_blind: int = 1
    big_blind: int = 2

    def __post_init__(self) -> None:
        if not isinstance(self.stacks, tuple) or not 2 <= len(self.stacks) <= 9:
            raise ValueError("Provide a tuple of 2 to 9 starting stacks")
        if any(type(n) is not int or n <= 0 for n in self.stacks):
            raise ValueError("Stacks must be positive integers")
        if type(self.button) is not int or not 0 <= self.button < len(self.stacks):
            raise ValueError("Button must be a seat at the table")
        if type(self.small_blind) is not int or type(self.big_blind) is not int:
            raise ValueError("Blinds must be integers")
        if not 0 < self.small_blind < self.big_blind:
            raise ValueError("Expected 0 < small blind < big blind")


@dataclass(frozen=True, slots=True)
class Action:
    seat: int
    move: Move
    target: int | None = None


@dataclass(frozen=True, slots=True)
class LegalActions:
    seat: int
    call_amount: int
    min_raise_to: int | None
    max_raise_to: int | None

    @property
    def moves(self) -> tuple[Move, ...]:
        choices = (Move.FOLD, Move.CALL) if self.call_amount else (Move.CHECK,)
        if self.min_raise_to is not None:
            return (*choices, Move.RAISE_TO)
        return choices

    def validate(self, action: Action) -> None:
        if type(action.seat) is not int or action.seat != self.seat:
            raise IllegalAction(f"Expected seat {self.seat} to act")
        if not isinstance(action.move, Move) or action.move not in self.moves:
            raise IllegalAction(f"Expected one of {self.moves}")
        if action.move is Move.RAISE_TO:
            if (
                type(action.target) is not int
                or self.min_raise_to is None
                or self.max_raise_to is None
                or not self.min_raise_to <= action.target <= self.max_raise_to
            ):
                raise IllegalAction(
                    f"Raise target must be between {self.min_raise_to} and {self.max_raise_to}"
                )
        elif action.target is not None:
            raise IllegalAction("Only raise_to accepts a target")


@dataclass(frozen=True, slots=True)
class Observation:
    table: Table
    seat: int
    hole_cards: tuple[Card, Card]
    board: tuple[Card, ...]
    street: Street
    stacks: tuple[int, ...]
    committed: tuple[int, ...]
    bets: tuple[int, ...]
    folded: frozenset[int]
    history: tuple[Action, ...]
    legal: LegalActions | None


def _adjust(values: tuple[int, ...], seat: int, change: int) -> tuple[int, ...]:
    return (*values[:seat], values[seat] + change, *values[seat + 1 :])


@dataclass(frozen=True, slots=True)
class Hand:
    """Private simulator state. Construct with start_hand and pass observe() to players."""

    table: Table
    deck: tuple[Card, ...] = field(repr=False)
    stacks: tuple[int, ...]
    committed: tuple[int, ...]
    bets: tuple[int, ...]
    last_full_raise: int
    street: Street = Street.PREFLOP
    actor: int | None = None
    folded: frozenset[int] = frozenset()
    acted: frozenset[int] = frozenset()
    history: tuple[Action, ...] = ()
    result: Settlement | None = None

    @property
    def board(self) -> tuple[Card, ...]:
        # Two rounds of hole cards, then burn/flop, burn/turn, burn/river.
        offset = 2 * len(self.stacks)
        positions = (1, 2, 3, 5, 7)
        count = (0, 3, 4, 5)[self.street]
        return tuple(self.deck[offset + i] for i in positions[:count])

    def hole_cards(self, seat: int) -> tuple[Card, Card]:
        size = len(self.stacks)
        if type(seat) is not int or not 0 <= seat < size:
            raise ValueError("Invalid seat")
        start = (seat - self.table.button - 1) % size
        return self.deck[start], self.deck[start + size]

    @property
    def _active(self) -> tuple[int, ...]:
        return tuple(i for i, stack in enumerate(self.stacks) if stack and i not in self.folded)

    @property
    def _price(self) -> int:
        # A short BB does not discount entry for players who can still bet
        # against one another. A lone player need only match actual chips.
        if self.street is Street.PREFLOP and len(self._active) > 1:
            return max(self.table.big_blind, max(self.bets))
        return max(self.bets)

    @property
    def legal(self) -> LegalActions | None:
        if self.actor is None:
            return None
        seat = self.actor
        price = self._price
        owed = price - self.bets[seat]
        stack = self.stacks[seat]
        # Use each player's own last action to account for cumulative short all-ins.
        reopened = seat not in self.acted or owed >= self.last_full_raise
        if reopened and stack > owed and len(self._active) > 1:
            maximum = self.bets[seat] + stack
            minimum = min(maximum, price + self.last_full_raise)
            return LegalActions(seat, owed, minimum, maximum)
        return LegalActions(seat, min(owed, stack), None, None)

    def observe(self, seat: int) -> Observation:
        return Observation(
            table=self.table,
            seat=seat,
            hole_cards=self.hole_cards(seat),
            board=self.board,
            street=self.street,
            stacks=self.stacks,
            committed=self.committed,
            bets=self.bets,
            folded=self.folded,
            history=self.history,
            legal=self.legal,
        )

    def apply(self, action: Action) -> Self:
        """Return a new state, completing forced runouts and payouts automatically."""
        legal = self.legal
        if legal is None:
            raise IllegalAction("Hand is complete")
        legal.validate(action)
        seat = action.seat
        payment = 0
        folded = self.folded
        increment = self.last_full_raise
        if action.move is Move.FOLD:
            folded = folded | {seat}
        elif action.move is Move.CALL:
            payment = legal.call_amount
        elif action.move is Move.RAISE_TO:
            assert action.target is not None
            payment = action.target - self.bets[seat]
            increment = max(increment, action.target - self._price)

        return replace(
            self,
            stacks=_adjust(self.stacks, seat, -payment),
            committed=_adjust(self.committed, seat, payment),
            bets=_adjust(self.bets, seat, payment),
            last_full_raise=increment,
            folded=folded,
            acted=self.acted | {seat},
            history=(*self.history, action),
        )._advance(seat)

    def _advance(self, after: int) -> Self:
        size = len(self.stacks)
        if len(self.folded) == size - 1:
            return self._finish()

        active = self._active
        price = self._price
        for step in range(1, size + 1):
            seat = (after + step) % size
            needs_turn = seat not in self.acted and len(active) > 1
            if seat in active and (needs_turn or self.bets[seat] < price):
                return replace(self, actor=seat)

        if self.street is Street.RIVER:
            return self._finish()

        # With fewer than two stacks left to bet, skip empty streets.
        runout = len(active) < 2
        next_state = replace(
            self,
            street=Street.RIVER if runout else Street(self.street + 1),
            bets=(0,) * size,
            acted=frozenset(),
            last_full_raise=self.table.big_blind,
        )
        return next_state._finish() if runout else next_state._advance(self.table.button)

    def _finish(self) -> Self:
        ranks = {}
        if len(self.folded) < len(self.stacks) - 1:
            ranks = {
                seat: evaluate(self.hole_cards(seat) + self.board)
                for seat in range(len(self.stacks))
                if seat not in self.folded
            }
        result = settle(self.committed, self.folded, self.table.button, ranks)
        final = tuple(
            stack + won + refund
            for stack, won, refund in zip(self.stacks, result.winnings, result.refunds, strict=True)
        )
        return replace(self, stacks=final, actor=None, result=result)


def start_hand(
    table: Table, *, seed: int | None = None, deck: Sequence[Card] | None = None
) -> Hand:
    """Post blinds, deal clockwise left of the button and find the first decision."""
    if deck is not None and seed is not None:
        raise ValueError("Specify either a deck or a seed")
    order = shuffled_deck(seed) if deck is None else tuple(deck)
    if len(order) != 52:
        raise ValueError("Expected a full 52-card deck")
    validate_cards(order)
    stacks, bets, bb = post_blinds(table)
    return Hand(
        table=table,
        deck=order,
        stacks=stacks,
        committed=bets,
        bets=bets,
        last_full_raise=table.big_blind,
    )._advance(bb)


def post_blinds(table: Table) -> tuple[tuple[int, ...], tuple[int, ...], int]:
    """Starting stacks, commitments and big blind seat, independent of the deal."""
    size = len(table.stacks)
    sb = table.button if size == 2 else (table.button + 1) % size
    bb = (sb + 1) % size
    bets = [0] * size
    bets[sb] = min(table.small_blind, table.stacks[sb])
    bets[bb] = min(table.big_blind, table.stacks[bb])
    stacks = tuple(stack - bets[i] for i, stack in enumerate(table.stacks))
    return stacks, tuple(bets), bb


def replay(table: Table, deck: Sequence[Card], actions: Iterable[Action]) -> Hand:
    """Replay any legal prefix, including a complete hand, with the original deal."""
    state = start_hand(table, deck=deck)
    for action in actions:
        state = state.apply(action)
    return state
