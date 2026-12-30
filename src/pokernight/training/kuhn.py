"""Full-tree, simultaneous counterfactual regret minimization for Kuhn poker.

A key is (private rank, public history). 'p' means check/fold and 'b' bet/call.
Strategies store the probability of 'b'. All values are net chips for player zero.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import permutations, product
from statistics import fmean

DEALS = tuple(permutations("JQK", 2))
KEYS = tuple(product("JQK", ("", "p", "b", "pb")))
Strategy = dict[tuple[str, str], float]
GAME_VALUE = -1 / 18


@dataclass(frozen=True)
class Solution:
    iterations: int
    average: Strategy
    value: float
    exploitability: float


def _payoff(deal: tuple[str, str], history: str) -> int | None:
    if history == "bp":
        return 1
    if history == "pbp":
        return -1
    if history in ("pp", "bb", "pbb"):
        win = "JQK".index(deal[0]) > "JQK".index(deal[1])
        stake = 1 if history == "pp" else 2
        return stake if win else -stake
    return None


def value(strategy: Strategy) -> float:
    def walk(deal, history):
        payoff = _payoff(deal, history)
        if payoff is not None:
            return payoff
        bet = strategy[deal[len(history) % 2], history]
        return (1 - bet) * walk(deal, history + "p") + bet * walk(deal, history + "b")

    return fmean(walk(deal, "") for deal in DEALS)


def exploitability(strategy: Strategy) -> float:
    """Half the sum of unilateral gains. Enumerate pure responses by information set."""

    def responses(player):
        keys = [key for key in KEYS if len(key[1]) % 2 == player]
        for actions in product((0.0, 1.0), repeat=len(keys)):
            yield value(strategy | dict(zip(keys, actions, strict=True)))

    return (max(responses(0)) - min(responses(1))) / 2


def _probability(weights: list[float]) -> float:
    passive, aggressive = (max(0, n) for n in weights)
    return aggressive / (passive + aggressive) if passive + aggressive else 0.5


def train(checkpoints: tuple[int, ...]) -> Iterator[Solution]:
    """Traverse every deal against one fixed strategy per iteration."""
    if not checkpoints or tuple(sorted(set(checkpoints))) != checkpoints or checkpoints[0] < 1:
        raise ValueError("Expected increasing positive iteration counts")
    regret = {key: [0.0, 0.0] for key in KEYS}
    total = {key: [0.0, 0.0] for key in KEYS}

    def visit(deal, history, reach, strategy):
        payoff = _payoff(deal, history)
        if payoff is not None:
            return payoff
        player = len(history) % 2
        key = (deal[player], history)
        bet = strategy[key]
        actions = (1 - bet, bet)
        scores = []
        for move, probability in zip("pb", actions, strict=True):
            child = list(reach)
            child[player] *= probability
            scores.append(visit(deal, history + move, child, strategy))
        expected = sum(p * score for p, score in zip(actions, scores, strict=True))
        sign = 1 if player == 0 else -1
        for i in range(2):
            # Chance is uniform, so its common factor cancels in both normalizations.
            regret[key][i] += sign * reach[1 - player] * (scores[i] - expected)
            total[key][i] += reach[player] * actions[i]
        return expected

    for step in range(1, checkpoints[-1] + 1):
        policy = {key: _probability(weights) for key, weights in regret.items()}
        for deal in DEALS:
            visit(deal, "", (1.0, 1.0), policy)
        if step in checkpoints:
            average = {key: _probability(weights) for key, weights in total.items()}
            yield Solution(step, average, value(average), exploitability(average))
