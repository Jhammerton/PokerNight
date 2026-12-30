"""Reference evaluator. Larger scores win, equal scores split the pot."""

from collections import Counter
from collections.abc import Sequence
from enum import IntEnum
from itertools import combinations
from typing import NamedTuple

from .cards import Card, validate_cards


class Category(IntEnum):
    HIGH_CARD = 0
    ONE_PAIR = 1
    TWO_PAIR = 2
    THREE_OF_A_KIND = 3
    STRAIGHT = 4
    FLUSH = 5
    FULL_HOUSE = 6
    FOUR_OF_A_KIND = 7
    STRAIGHT_FLUSH = 8


class HandRank(NamedTuple):
    category: Category
    tiebreak: tuple[int, ...]


def _rank_five(cards: tuple[Card, ...]) -> HandRank:
    counts = Counter(card.rank for card in cards)
    if len(counts) == 5:
        ranks = tuple(sorted(counts, reverse=True))
        flush = all(card.suit == cards[0].suit for card in cards[1:])
        wheel = ranks == (14, 5, 4, 3, 2)
        if wheel or ranks[0] - ranks[-1] == 4:
            category = Category.STRAIGHT_FLUSH if flush else Category.STRAIGHT
            return HandRank(category, (5 if wheel else ranks[0],))
        return HandRank(Category.FLUSH if flush else Category.HIGH_CARD, ranks)

    # Group by multiplicity, then rank. E.g. JJAA3 compares as (A, J, 3).
    ordered = tuple(sorted(counts, key=lambda rank: (counts[rank], rank), reverse=True))
    match counts[ordered[0]], counts[ordered[1]]:
        case 4, _:
            category = Category.FOUR_OF_A_KIND
        case 3, 2:
            category = Category.FULL_HOUSE
        case 3, _:
            category = Category.THREE_OF_A_KIND
        case 2, 2:
            category = Category.TWO_PAIR
        case _:
            category = Category.ONE_PAIR
    return HandRank(category, ordered)


def evaluate(cards: Sequence[Card]) -> HandRank:
    """Return the strongest five-card score among five, six or seven distinct cards."""
    if not 5 <= len(cards) <= 7:
        raise ValueError("Expected five to seven cards")
    validate_cards(cards)
    return max(map(_rank_five, combinations(cards, 5)))
