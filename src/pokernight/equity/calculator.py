"""Fractional showdown shares under uniform, card-disjoint unknown holdings."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from math import comb, fsum, log, sqrt
from random import Random

from pokernight.engine import FULL_DECK, Card, evaluate
from pokernight.engine.cards import validate_cards

Cards = tuple[Card, ...]


@dataclass(frozen=True, slots=True)
class Scenario:
    """Each opponent is either a known pair of cards or None for a uniform holding."""

    hero: Cards
    board: Cards = ()
    opponents: tuple[Cards | None, ...] = (None,)

    def __post_init__(self) -> None:
        if not isinstance(self.opponents, tuple) or not 1 <= len(self.opponents) <= 8:
            raise ValueError("Supply a tuple of one to eight opponents")
        if not isinstance(self.board, tuple) or len(self.board) not in (0, 3, 4, 5):
            raise ValueError("Expected a board of zero, three, four or five cards")
        for hand in (self.hero, *self.known):
            if not isinstance(hand, tuple) or len(hand) != 2:
                raise ValueError("Each known hand must be a pair of cards")
        validate_cards(self.visible)

    @property
    def known(self) -> tuple[Cards, ...]:
        return tuple(hand for hand in self.opponents if hand is not None)

    @property
    def visible(self) -> Cards:
        return self.hero + self.board + tuple(card for hand in self.known for card in hand)

    @property
    def remaining(self) -> Cards:
        blocked = set(self.visible)
        return tuple(card for card in FULL_DECK if card not in blocked)

    @property
    def outcomes(self) -> int:
        """Count unlabeled board runouts and unordered hands at labeled seats."""
        missing = 5 - len(self.board)
        available = len(self.remaining)
        count = comb(available, missing)
        for i in range(self.opponents.count(None)):
            count *= comb(available - missing - 2 * i, 2)
        return count


@dataclass(frozen=True, slots=True)
class EquityResult:
    samples: int
    seed: int | None  # None denotes a census.
    wins: int
    ties: int
    losses: int
    equity: float
    standard_error: float
    interval95: tuple[float, float]


def _holdings(remaining: Cards, players: int) -> Iterator[tuple[Cards, ...]]:
    if not players:
        yield ()
        return
    for pair in combinations(remaining, 2):
        if players == 1:
            yield (pair,)
        else:
            rest = tuple(card for card in remaining if card not in pair)
            for others in _holdings(rest, players - 1):
                yield (pair, *others)


def _enumerate(scenario: Scenario) -> Iterator[tuple[Cards, tuple[Cards, ...]]]:
    pool = scenario.remaining
    unknown = scenario.opponents.count(None)
    for runout in combinations(pool, 5 - len(scenario.board)):
        remaining = tuple(card for card in pool if card not in runout)
        for hands in _holdings(remaining, unknown):
            yield scenario.board + runout, hands


def _draw(
    scenario: Scenario, samples: int, rng: Random
) -> Iterator[tuple[Cards, tuple[Cards, ...]]]:
    pool = scenario.remaining
    missing = 5 - len(scenario.board)
    count = missing + 2 * scenario.opponents.count(None)
    for _ in range(samples):
        draw = tuple(rng.sample(pool, count))
        hands = tuple(draw[i : i + 2] for i in range(missing, count, 2))
        yield scenario.board + draw[:missing], hands


def _measure(
    scenario: Scenario,
    deals: Iterable[tuple[Cards, tuple[Cards, ...]]],
    seed: int | None,
) -> EquityResult:
    known = scenario.known

    @lru_cache(maxsize=64)
    def fixed_ranks(board: Cards):
        # Repeated boards are common on the river and turn. Bound memory preflop.
        return evaluate(scenario.hero + board), tuple(evaluate(h + board) for h in known)

    # Bucket zero is a loss. Bucket k>0 earns 1/k of the common pot.
    counts = [0] * (len(scenario.opponents) + 2)
    for board, hands in deals:
        hero, fixed = fixed_ranks(board)
        opponents = fixed + tuple(evaluate(hand + board) for hand in hands)
        winners = 0 if max(opponents) > hero else 1 + opponents.count(hero)
        counts[winners] += 1

    n = sum(counts)
    shares = [0.0] + [1 / k for k in range(1, len(counts))]
    mean = fsum(c * s for c, s in zip(counts, shares, strict=True)) / n
    if seed is None:
        error = radius = 0.0
    else:
        ss = fsum(c * (s - mean) ** 2 for c, s in zip(counts, shares, strict=True))
        error = sqrt(ss / (n * (n - 1)))
        # Two-sided Hoeffding bound for independent shares in [0, 1].
        radius = sqrt(log(2 / 0.05) / (2 * n))
    return EquityResult(
        samples=n,
        seed=seed,
        wins=counts[1],
        ties=sum(counts[2:]),
        losses=counts[0],
        equity=mean,
        standard_error=error,
        interval95=(max(0.0, mean - radius), min(1.0, mean + radius)),
    )


def estimate(scenario: Scenario, *, samples: int, seed: int) -> EquityResult:
    """Draw independent deals. A local seeded generator never mutates the deck RNG."""
    if type(samples) is not int or samples < 2:
        raise ValueError("At least two samples are required to estimate standard error")
    if type(seed) is not int:
        raise ValueError("Expected an integer simulation seed")
    return _measure(scenario, _draw(scenario, samples, Random(seed)), seed)


def exact(scenario: Scenario, *, max_outcomes: int = 100_000) -> EquityResult:
    """Enumerate equiprobable outcomes, guarding against accidental huge censuses."""
    if type(max_outcomes) is not int or max_outcomes < 1:
        raise ValueError("max_outcomes must be a positive integer")
    if scenario.outcomes > max_outcomes:
        raise ValueError(f"{scenario.outcomes:,} outcomes exceed the limit. Use estimate instead.")
    return _measure(scenario, _enumerate(scenario), None)
