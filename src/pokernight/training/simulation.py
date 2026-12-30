"""Run simulated hands with no access to future cards at the policy boundary."""

from collections.abc import Sequence
from random import Random

from pokernight.engine import Card, Hand, Table, start_hand

from .agents import Policy


def play(
    table: Table, deck: Sequence[Card], policies: Sequence[Policy], seeds: Sequence[int]
) -> Hand:
    """Create independent per-seat streams. Only the simulator receives the ordered deck."""
    if len(policies) != len(table.stacks) or len(seeds) != len(policies):
        raise ValueError("Each seat needs one policy and one random seed")
    streams = [Random(seed) for seed in seeds]
    hand = start_hand(table, deck=deck)
    while hand.actor is not None:
        seat = hand.actor
        action = policies[seat](hand.observe(seat), streams[seat])
        hand = hand.apply(action)
    return hand
