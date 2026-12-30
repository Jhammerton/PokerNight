import pytest

from pokernight.engine import Action, Move, Table, shuffled_deck, start_hand
from pokernight.training.heads_up import FEATURES, decision, reward


def test_amounts_include_the_call_and_previous_blind():
    hand = start_hand(Table((40, 40)), seed=1)
    state = decision(hand.observe(0))
    assert len(state.features) == len(FEATURES)
    assert state.mask == (True, True, True, True, True)
    assert [a.target for a in state.choices] == [None, None, 4, 6, 40]
    hand = hand.apply(Action(0, Move.RAISE_TO, 6))
    options = decision(hand.observe(1)).choices
    assert options[2].target == 12 and options[3].target == 18


def test_distinct_moves_and_short_stack_aliasing():
    hand = start_hand(Table((4, 40)), seed=2)
    state = decision(hand.observe(0))
    assert state.mask == (True, True, False, False, True)
    hand = hand.apply(state.choices[4])
    assert decision(hand.observe(1)).mask == (True, True, False, False, False)
    hand = hand.apply(Action(1, Move.CALL))
    assert reward(hand, 0) == -reward(hand, 1)
    with pytest.raises(ValueError):
        decision(hand.observe(0))


def test_blinds_count_in_terminal_reward():
    hand = start_hand(Table((40, 40)), seed=5)
    with pytest.raises(ValueError):
        reward(hand, 0)
    hand = hand.apply(Action(0, Move.FOLD))
    assert (reward(hand, 0), reward(hand, 1)) == (-1, 1)


def test_features_hide_private_cards_and_future_runout():
    deck = shuffled_deck(101)
    other = list(deck)
    other[0], other[9] = other[9], other[0]
    a, b = (start_hand(Table((40, 40)), deck=d) for d in (deck, other))
    assert a.hole_cards(1) != b.hole_cards(1)
    assert decision(a.observe(0)) == decision(b.observe(0))
    with pytest.raises(ValueError):
        decision(a.observe(1))


@pytest.mark.parametrize("restricted", [False, True])
def test_generated_action_masks_only_expose_distinct_legal_choices(restricted):
    from random import Random

    rng = Random(25)
    for _ in range(200):
        hand = start_hand(
            Table((rng.randint(2, 100), rng.randint(2, 100))), seed=rng.getrandbits(32)
        )
        while hand.actor is not None:
            state = decision(hand.observe(hand.actor), shove_only=restricted)
            available = [a for a in state.choices if a is not None]
            assert len(set(available)) == len(available)
            assert all(0 <= x <= 1 for x in state.features)
            if restricted:
                assert state.choices[2:4] == (None, None)
            for choice in available:
                hand.legal.validate(choice)
            hand = hand.apply(rng.choice(available))
