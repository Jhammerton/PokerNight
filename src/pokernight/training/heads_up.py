"""Observation and discrete action adapter for two-player Hold'em simulations."""

from collections import Counter
from dataclasses import dataclass

from pokernight.engine import Action, Hand, Move, Observation, evaluate

SLOTS = ("fold", "check_call", "half_pot", "pot", "all_in")
FEATURES = (
    "button",
    "preflop",
    "flop",
    "turn",
    "river",
    "high",
    "low",
    "pair",
    "suited",
    "gap",
    "board_high",
    "board_pair",
    "suit_count",
    "made_category",
    "made_high",
    "made_second",
    "pot",
    "call_fraction",
    "stack",
    "other_stack",
    "current_bet",
    "can_raise",
)


@dataclass(frozen=True, slots=True)
class Decision:
    features: tuple[float, ...]
    choices: tuple[Action | None, ...]

    @property
    def mask(self) -> tuple[bool, ...]:
        return tuple(choice is not None for choice in self.choices)


def decision(view: Observation, *, shove_only: bool = False) -> Decision:
    """Build a decision solely from a seat's information at the current action."""
    legal = view.legal
    seat = view.seat
    if len(view.stacks) != 2 or legal is None or legal.seat != seat:
        raise ValueError("Expected the acting seat of a heads-up hand")
    cost = legal.call_amount
    pot = sum(view.committed)
    price = view.bets[seat] + cost
    choices = [
        Action(seat, Move.FOLD) if cost else None,
        Action(seat, Move.CALL if cost else Move.CHECK),
        None,
        None,
        None,
    ]
    lo, hi = legal.min_raise_to, legal.max_raise_to
    if lo is not None and hi is not None:
        choices[4] = Action(seat, Move.RAISE_TO, hi)
        if not shove_only:
            # Add a fraction of the pot after calling. Keep just one slot per target.
            used = {hi}
            for index, increment in ((2, (pot + cost) // 2), (3, pot + cost)):
                target = min(hi, max(lo, price + increment))
                if target not in used:
                    choices[index] = Action(seat, Move.RAISE_TO, target)
                    used.add(target)

    a, b = view.hole_cards
    high, low = max(a.rank, b.rank), min(a.rank, b.rank)
    visible = view.hole_cards + view.board
    board = [c.rank for c in view.board]
    rank = evaluate(visible) if board else None
    tiebreak = rank.tiebreak if rank else ()
    chips = sum(view.table.stacks)
    features = (
        seat == view.table.button,
        *(view.street == i for i in range(4)),
        high / 14,
        low / 14,
        high == low,
        a.suit == b.suit,
        (high - low) / 12,
        max(board, default=0) / 14,
        len(set(board)) != len(board),
        max(Counter(c.suit for c in visible).values()) / 7,
        rank.category / 8 if rank else 0,
        tiebreak[0] / 14 if tiebreak else 0,
        tiebreak[1] / 14 if len(tiebreak) > 1 else 0,
        pot / chips,
        cost / (pot + cost),
        view.stacks[seat] / chips,
        view.stacks[1 - seat] / chips,
        price / chips,
        lo is not None,
    )
    return Decision(tuple(map(float, features)), tuple(choices))


def reward(hand: Hand, seat: int) -> int:
    """Terminal chip change, including blind payments and refunds."""
    if hand.result is None or len(hand.stacks) != 2 or seat not in (0, 1):
        raise ValueError("Expected a completed heads-up hand and a valid seat")
    return hand.stacks[seat] - hand.table.stacks[seat]
