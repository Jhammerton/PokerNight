"""Contextual bandit for 20 BB heads-up simulations. One plan per deal."""

import json
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from random import Random

from pokernight.engine import Action, Category, Move, Observation, Street, evaluate

from .agents import check_call, rule_based


@dataclass(frozen=True)
class Profile:
    observed: int = 0
    folds: int = 0
    raises: int = 0
    large: int = 0

    def update(self, history: tuple[Action, ...], rival: int) -> "Profile":
        first = next((action for action in history if action.seat == rival), None)
        if first is None:
            return self
        return Profile(
            self.observed + 1,
            self.folds + (first.move == Move.FOLD),
            self.raises + (first.move == Move.RAISE_TO),
            self.large + ((first.target or 0) >= 20),
        )

    def rates(self):
        # Four prior observations moderate early estimates.
        return tuple(
            (count + prior) / (self.observed + 4)
            for count, prior in zip((self.folds, self.raises, self.large), (1, 1, 0.5), strict=True)
        )


def features(view: Observation, profile: Profile, contextual=True):
    a, b = view.hole_cards
    high, low = sorted((a.rank, b.rank), reverse=True)
    cards = (
        1.0,
        (high - 10) / 5,
        (low - 6) / 6,
        float(high == low),
        float(a.suit == b.suit),
        float(view.table.button == view.seat),
        float(high == low) * (high - 8) / 6,
    )
    context = (1.0, *profile.rates()) if contextual else (1.0,)
    return tuple(x * y for x in cards for y in context)


def shove(view: Observation, rng: Random) -> Action:
    target = view.legal.max_raise_to
    if target is not None:
        return Action(view.seat, Move.RAISE_TO, target)
    return check_call(view, rng)


def value(view: Observation, rng: Random) -> Action:
    if view.street == Street.PREFLOP:
        return check_call(view, rng)
    rank = evaluate(view.hole_cards + view.board)
    if rank.category >= Category.ONE_PAIR:
        return shove(view, rng)
    return rule_based(view, rng)


PLANS = {"shove": shove, "call": check_call, "tight": rule_based, "value": value}


@cache
def weights():
    return json.loads(files(__package__).joinpath("adaptive.json").read_text(encoding="utf8"))


def choose(view: Observation, profile: Profile, model, contextual=True):
    inputs = features(view, profile, contextual)

    def score(name):
        return sum(x * w for x, w in zip(inputs, model[name], strict=True))

    return max(PLANS, key=score)


def adaptive(view: Observation, rng: Random, profile: Profile) -> Action:
    plan = choose(view, profile, weights())
    return PLANS[plan](view, rng)
