"""Settle matched wagers independently of the betting state machine."""

from dataclasses import dataclass

from .evaluator import HandRank


@dataclass(frozen=True, slots=True)
class Pot:
    amount: int
    eligible: tuple[int, ...]
    winners: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Settlement:
    pots: tuple[Pot, ...]
    winnings: tuple[int, ...]
    refunds: tuple[int, ...]


def settle(
    committed: tuple[int, ...],
    folded: frozenset[int],
    button: int,
    ranks: dict[int, HandRank],
) -> Settlement:
    """Settle a legal terminal hand. Ranks may be empty on a fold win."""
    size = len(committed)
    live = tuple(seat for seat in range(size) if seat not in folded)
    # A unique largest wager is matched only up to the second-largest commitment.
    cap = sorted(committed)[-2]
    refunds = tuple(max(0, amount - cap) for amount in committed)
    winnings = [0] * size
    pots = []

    # Only changes in eligibility create new pots. Splitting at a folded
    # player's contribution could award an extra odd chip on a tied board.
    lower = 0
    for upper in sorted({min(committed[seat], cap) for seat in live}):
        amount = sum(max(0, min(value, upper) - lower) for value in committed)
        eligible = tuple(seat for seat in live if committed[seat] >= upper)
        if len(eligible) == 1:
            winners = eligible
        else:
            best = max(ranks[seat] for seat in eligible)
            winners = tuple(seat for seat in eligible if ranks[seat] == best)
        clockwise = sorted(winners, key=lambda seat: (seat - button - 1) % size)
        share, remainder = divmod(amount, len(winners))
        for position, seat in enumerate(clockwise):
            winnings[seat] += share + int(position < remainder)
        pots.append(Pot(amount, eligible, tuple(clockwise)))
        lower = upper
    return Settlement(tuple(pots), tuple(winnings), refunds)
