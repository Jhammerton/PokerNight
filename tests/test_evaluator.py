from collections import Counter
from itertools import combinations
from math import comb

import pytest

from pokernight.engine.cards import FULL_DECK, Card, parse_cards, shuffled_deck
from pokernight.engine.evaluator import Category, HandRank, evaluate


def test_deck_round_trip_and_local_randomness():
    assert len(set(FULL_DECK)) == 52
    assert {Card.parse(str(c)) for c in FULL_DECK} == set(FULL_DECK)
    assert parse_cards("aS tD") == (Card(14, "s"), Card(10, "d"))
    assert shuffled_deck(42) == shuffled_deck(42) != shuffled_deck(1)
    assert set(shuffled_deck(42)) == set(FULL_DECK)


@pytest.mark.parametrize("text", ["As AS", "1h", "10d", "Ax", "2", "zz"])
def test_invalid_cards(text):
    with pytest.raises(ValueError):
        parse_cards(text)


@pytest.mark.parametrize("cards", [FULL_DECK[:4], FULL_DECK[:8], FULL_DECK[:4] + FULL_DECK[:1]])
def test_invalid_evaluation(cards):
    with pytest.raises(ValueError):
        evaluate(cards)


@pytest.mark.parametrize(
    ("text", "category", "tiebreak"),
    [
        ("As Td 8c 5c 2h", Category.HIGH_CARD, (14, 10, 8, 5, 2)),
        ("As Ad Kh Qc 7s 6d", Category.ONE_PAIR, (14, 13, 12, 7)),
        ("3d 3c 8h 8s Ad Ac 5h", Category.TWO_PAIR, (14, 8, 5)),
        ("3d 3c 3h 6d 8s", Category.THREE_OF_A_KIND, (3, 8, 6)),
        ("As 2d 3c 4h 5s", Category.STRAIGHT, (5,)),
        ("As 2d 3c 4h 5s 6h 6s", Category.STRAIGHT, (6,)),
        ("Ah Jh 9h 8h 4h 2h 2s", Category.FLUSH, (14, 11, 9, 8, 4)),
        ("3d 3c 3h Ah Ac As Kc", Category.FULL_HOUSE, (14, 3)),
        ("3d 3c 3h 3s 4s As", Category.FOUR_OF_A_KIND, (3, 14)),
        ("As 2s 3s 4s 5s", Category.STRAIGHT_FLUSH, (5,)),
        ("Ah Kh Qh Jh Th 2d 4d", Category.STRAIGHT_FLUSH, (14,)),
    ],
)
def test_best_five(text, category, tiebreak):
    cards = parse_cards(text)
    assert evaluate(cards) == evaluate(cards[::-1]) == HandRank(category, tiebreak)


def test_kickers_and_board_ties():
    board = parse_cards("Ah Ad 6s 3c 7d")
    assert evaluate(board + parse_cards("Ks Qs")) > evaluate(board + parse_cards("Kc Js"))
    board = parse_cards("Ah Kh Qh Jh Th")
    assert evaluate(board + parse_cards("Ac As")) == evaluate(board + parse_cards("2c 3s"))


@pytest.mark.exhaustive
def test_all_five_card_hands():
    counts = Counter(evaluate(hand).category for hand in combinations(FULL_DECK, 5))
    # Closed-form counts exclude stronger overlapping categories.
    straight_flush = 10 * 4
    straight = 10 * 4**5 - straight_flush
    flush = 4 * comb(13, 5) - straight_flush
    assert counts == {
        Category.HIGH_CARD: (comb(13, 5) - 10) * (4**5 - 4),
        Category.ONE_PAIR: 13 * comb(4, 2) * comb(12, 3) * 4**3,
        Category.TWO_PAIR: comb(13, 2) * comb(4, 2) ** 2 * 11 * 4,
        Category.THREE_OF_A_KIND: 13 * 4 * comb(12, 2) * 4**2,
        Category.STRAIGHT: straight,
        Category.FLUSH: flush,
        Category.FULL_HOUSE: 13 * 4 * 12 * comb(4, 2),
        Category.FOUR_OF_A_KIND: 13 * 48,
        Category.STRAIGHT_FLUSH: straight_flush,
    }
