"""Physical cards. A deck is always in first-card-first deal order."""

from collections.abc import Sequence
from dataclasses import dataclass
from random import Random

RANKS = "23456789TJQKA"
SUITS = "cdhs"


@dataclass(frozen=True, slots=True)
class Card:
    rank: int
    suit: str

    def __post_init__(self) -> None:
        if type(self.rank) is not int or not 2 <= self.rank <= 14:
            raise ValueError("Card rank must be an integer from 2 to 14")
        if not isinstance(self.suit, str) or len(self.suit) != 1 or self.suit not in SUITS:
            raise ValueError("Suit must be c, d, h or s")

    def __str__(self) -> str:
        return RANKS[self.rank - 2] + self.suit

    @classmethod
    def parse(cls, code: str) -> "Card":
        if len(code) != 2 or code[0].upper() not in RANKS:
            raise ValueError(f"Expected a two-character card such as As or Td, got {code!r}")
        return cls(RANKS.index(code[0].upper()) + 2, code[1].lower())


FULL_DECK = tuple(Card(rank, suit) for suit in SUITS for rank in range(2, 15))


def validate_cards(cards: Sequence[Card]) -> None:
    if not all(isinstance(card, Card) for card in cards):
        raise ValueError("Expected Card objects")
    if len(set(cards)) != len(cards):
        raise ValueError("Duplicate card")


def parse_cards(text: str) -> tuple[Card, ...]:
    cards = tuple(Card.parse(code) for code in text.split())
    validate_cards(cards)
    return cards


def shuffled_deck(seed: int | None = None) -> tuple[Card, ...]:
    cards = list(FULL_DECK)
    Random(seed).shuffle(cards)
    return tuple(cards)
