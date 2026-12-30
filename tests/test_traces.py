"""Reproducible legal traces across stack sizes, positions and all supported seat counts."""

from random import Random

import pytest

from pokernight.engine import Action, Move, Table, replay, start_hand


@pytest.mark.parametrize("size", range(2, 10))
def test_generated_hands(size):
    for seed in range(100):
        rng = Random(size * 1000 + seed)
        stacks = tuple(rng.randint(1, 150) for _ in range(size))
        table = Table(stacks, button=rng.randrange(size), small_blind=2, big_blind=5)
        state = start_hand(table, seed=seed)
        while state.result is None:
            legal = state.legal
            assert len(state.history) < 1000, (size, seed)
            assert legal.seat not in state.folded
            assert state.stacks[legal.seat] > 0
            assert sum(state.stacks) + sum(state.committed) == sum(stacks)
            assert all(0 <= state.bets[i] <= state.committed[i] <= stacks[i] for i in range(size))
            move = rng.choice(legal.moves)
            target = None
            if move is Move.RAISE_TO:
                lo, hi = legal.min_raise_to, legal.max_raise_to
                target = rng.choice([lo, hi, rng.randint(lo, hi)])
            state = state.apply(Action(legal.seat, move, target))

        assert sum(state.stacks) == sum(stacks)
        assert min(state.stacks) >= 0
        assert state.actor is None
        cards = list(state.board)
        for seat in range(size):
            cards.extend(state.hole_cards(seat))
        assert len(set(cards)) == len(cards)
        result = state.result
        assert sum(result.winnings) + sum(result.refunds) == sum(state.committed)
        assert sum(pot.amount for pot in result.pots) == sum(result.winnings)
        for pot in result.pots:
            assert pot.amount > 0
            assert set(pot.winners) <= set(pot.eligible)
            assert state.folded.isdisjoint(pot.eligible)
        assert replay(table, state.deck, state.history) == state
