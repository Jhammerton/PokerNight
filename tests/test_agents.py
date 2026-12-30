from random import Random

import pytest

from pokernight.engine import (
    FULL_DECK,
    Action,
    Move,
    Table,
    parse_cards,
    replay,
    shuffled_deck,
    start_hand,
)
from pokernight.training.agents import BASELINES, check_call, random_legal, rule_based
from pokernight.training.simulation import play


def deal(prefix):
    cards = parse_cards(prefix)
    return cards + tuple(c for c in FULL_DECK if c not in cards)


@pytest.mark.parametrize("policy", BASELINES.values())
def test_actor_cannot_see_changed_opponent_burn_or_future_cards(policy):
    table = Table((80, 80))
    actions = [Action(0, Move.CALL), Action(1, Move.CHECK)]
    # Seat 1 acts first on the flop. Seat 0 has cards 1 and 3.
    original = shuffled_deck(65)
    changed = list(original)
    changed[1], changed[3], changed[4], changed[9], changed[11] = (
        original[9],
        original[11],
        original[1],
        original[4],
        original[3],
    )
    a = replay(table, original, actions)
    b = replay(table, changed, actions)
    assert a.hole_cards(0) != b.hole_cards(0)
    assert a.actor == b.actor == 1
    assert a.observe(1) == b.observe(1)
    assert policy(a.observe(1), Random(12)) == policy(b.observe(1), Random(12))
    with pytest.raises(ValueError):
        policy(a.observe(0), Random(12))


def test_random_policy_can_choose_each_move_and_raise_boundary():
    hand = start_hand(Table((5, 20)), seed=900)
    rng = Random(10)
    assert {random_legal(hand.observe(0), rng) for _ in range(200)} == {
        Action(0, Move.FOLD),
        Action(0, Move.CALL),
        Action(0, Move.RAISE_TO, 4),
        Action(0, Move.RAISE_TO, 5),
    }


def test_rule_opens_premium_within_stack_and_folds_weak_hand():
    table = Table((5, 20))
    aces = start_hand(table, deck=deal("2d As 3h Ac"))
    weak = start_hand(table, deck=deal("2d 7s 3h 2c"))
    assert rule_based(aces.observe(0), Random(1)) == Action(0, Move.RAISE_TO, 5)
    assert rule_based(weak.observe(0), Random(1)) == Action(0, Move.FOLD)


def test_rule_bets_half_pot_with_flopped_set():
    flop = replay(
        Table((40, 40)),
        deal("Ad 2c As 4h 3c Ah Qs 9d"),
        [Action(0, Move.RAISE_TO, 6), Action(1, Move.CALL)],
    )
    assert rule_based(flop.observe(1), Random(0)) == Action(1, Move.RAISE_TO, 6)


@pytest.mark.parametrize("size", range(2, 10))
def test_legal_play_from_all_positions(size):
    table = Table(tuple(range(2, 2 + size)))
    for seed in range(15):
        policies = [list(BASELINES.values())[(seat + seed) % 3] for seat in range(size)]
        hand = play(table, shuffled_deck(seed), policies, range(seed, seed + size))
        assert hand.result is not None
        assert sum(hand.stacks) == sum(table.stacks)
        assert replay(table, hand.deck, hand.history) == hand


def test_check_call_reaches_showdown_and_requires_correct_seating():
    table = Table((200, 200))
    hand = play(table, FULL_DECK, [check_call] * 2, [1, 2])
    assert hand.committed == (2, 2)
    assert len(hand.history) == 8 and len(hand.board) == 5
    with pytest.raises(ValueError):
        play(table, FULL_DECK, [check_call], [1, 2])
