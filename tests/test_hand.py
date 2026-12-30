from dataclasses import FrozenInstanceError

import pytest

from pokernight.engine import (
    FULL_DECK,
    Action,
    IllegalAction,
    LegalActions,
    Move,
    Street,
    Table,
    parse_cards,
    replay,
    start_hand,
)


def rigged_deck(prefix):
    top = parse_cards(prefix)
    return top + tuple(card for card in FULL_DECK if card not in top)


@pytest.mark.parametrize("stacks", [(), (1,), (1,) * 10, (12, 0), (-1, 2), (2, 1.5), (True, 1)])
def test_stack_limits(stacks):
    with pytest.raises(ValueError):
        Table(stacks)


@pytest.mark.parametrize(
    "options",
    [{"button": -1}, {"button": 2}, {"small_blind": 0}, {"big_blind": 1}, {"big_blind": 2.5}],
)
def test_table_configuration(options):
    with pytest.raises(ValueError):
        Table((10, 10), **options)


def test_deck_validation():
    table = Table((10, 10))
    with pytest.raises(ValueError):
        start_hand(table, deck=FULL_DECK[:-1])
    with pytest.raises(ValueError):
        start_hand(table, deck=FULL_DECK[:-1] + FULL_DECK[:1])
    with pytest.raises(ValueError):
        start_hand(table, seed=1, deck=FULL_DECK)


def test_heads_up_dealing_order_blinds_and_burns():
    table = Table((50, 50), button=1)
    hand = start_hand(table, deck=FULL_DECK)
    assert hand.hole_cards(0) == (FULL_DECK[0], FULL_DECK[2])
    assert hand.hole_cards(1) == (FULL_DECK[1], FULL_DECK[3])
    assert hand.stacks == (48, 49)
    assert hand.legal == LegalActions(1, 1, 4, 50)
    hand = hand.apply(Action(1, Move.CALL))
    assert hand.legal == LegalActions(0, 0, 4, 50)
    hand = hand.apply(Action(0, Move.CHECK))
    for street, indices in [
        (Street.FLOP, (5, 6, 7)),
        (Street.TURN, (5, 6, 7, 9)),
        (Street.RIVER, (5, 6, 7, 9, 11)),
    ]:
        assert hand.street == street
        assert hand.board == tuple(FULL_DECK[i] for i in indices)
        assert hand.bets == (0, 0)
        assert hand.legal == LegalActions(0, 0, 2, 48)
        hand = hand.apply(Action(0, Move.CHECK)).apply(Action(1, Move.CHECK))
    assert hand.result is not None
    assert hand.legal is None
    assert replay(table, hand.deck, hand.history) == hand


def test_multiway_button_wraparound_and_raise_increment():
    hand = start_hand(Table((100,) * 4, button=2, small_blind=2, big_blind=5), seed=9)
    assert hand.bets == (5, 0, 0, 2)
    assert hand.legal == LegalActions(1, 5, 10, 100)
    hand = hand.apply(Action(1, Move.RAISE_TO, 17))
    assert hand.legal == LegalActions(2, 17, 29, 100)
    hand = hand.apply(Action(2, Move.FOLD)).apply(Action(3, Move.CALL))
    assert hand.legal == LegalActions(0, 12, 29, 100)
    hand = hand.apply(Action(0, Move.CALL))
    assert hand.street is Street.FLOP
    assert hand.legal == LegalActions(3, 0, 5, 83)
    hand = hand.apply(Action(3, Move.RAISE_TO, 9))
    assert hand.legal == LegalActions(0, 9, 18, 83)


@pytest.mark.parametrize(
    "action",
    [
        Action(1, Move.CALL),
        Action(0, Move.CHECK),
        Action(0, Move.CALL, 2),
        Action(0, Move.RAISE_TO),
        Action(0, Move.RAISE_TO, 3),
        Action(0, Move.RAISE_TO, 4.5),
        Action(0, Move.RAISE_TO, 21),
        Action(0, "fold"),
        Action(False, Move.FOLD),
    ],
)
def test_illegal_moves_leave_original_untouched(action):
    hand = start_hand(Table((20,) * 3), seed=1)
    with pytest.raises(IllegalAction):
        hand.apply(action)
    assert hand == start_hand(hand.table, seed=1)
    with pytest.raises(FrozenInstanceError):
        hand.actor = 1


def test_no_open_fold_or_empty_call():
    hand = start_hand(Table((30, 30)), seed=2).apply(Action(0, Move.CALL))
    for move in [Move.FOLD, Move.CALL]:
        with pytest.raises(IllegalAction):
            hand.apply(Action(1, move))


def test_collect_blinds_without_board_or_showdown():
    hand = start_hand(Table((20, 20, 20)), seed=1)
    hand = hand.apply(Action(0, Move.RAISE_TO, 8))
    hand = hand.apply(Action(1, Move.FOLD)).apply(Action(2, Move.FOLD))
    assert hand.stacks == (23, 19, 18)
    assert hand.result.refunds == (6, 0, 0)
    assert hand.result.winnings == (5, 0, 0)
    assert hand.board == ()
    assert hand.actor is None
    with pytest.raises(IllegalAction):
        hand.apply(Action(0, Move.CHECK))


def test_short_blinds_and_lone_player_decisions():
    table = Table((100, 100, 3), small_blind=2, big_blind=10)
    hand = start_hand(table, seed=1)
    assert hand.legal == LegalActions(0, 10, 20, 100)
    hand = hand.apply(Action(0, Move.FOLD))
    assert hand.legal == LegalActions(1, 1, None, None)
    hand = hand.apply(Action(1, Move.CALL))
    assert hand.result.pots[0].amount == 6
    assert len(hand.board) == 5
    assert hand.bets == (0, 0, 0)
    hand = start_hand(Table((1, 100)), seed=3)
    assert hand.result.refunds == (0, 1)
    assert hand.result.pots[0].amount == 2


def test_short_all_in_cannot_reopen_betting_for_prior_raiser():
    hand = start_hand(Table((100, 13, 100)), seed=4)
    hand = hand.apply(Action(0, Move.RAISE_TO, 10))
    assert hand.legal == LegalActions(1, 9, 13, 13)
    hand = hand.apply(Action(1, Move.RAISE_TO, 13))
    assert hand.legal == LegalActions(2, 11, 21, 100)
    hand = hand.apply(Action(2, Move.CALL))
    assert hand.legal == LegalActions(0, 3, None, None)
    with pytest.raises(IllegalAction):
        hand.apply(Action(0, Move.RAISE_TO, 21))
    hand = hand.apply(Action(0, Move.CALL))
    assert hand.legal == LegalActions(2, 0, 2, 87)


def test_cumulative_short_all_ins_reopen_only_for_players_facing_full_increment():
    hand = start_hand(Table((100, 18, 100, 100, 13)), seed=0)
    for action in (
        Action(3, Move.RAISE_TO, 10),
        Action(4, Move.RAISE_TO, 13),
        Action(0, Move.CALL),
        Action(1, Move.RAISE_TO, 18),
        Action(2, Move.FOLD),
    ):
        hand = hand.apply(action)
    assert hand.legal == LegalActions(3, 8, 26, 100)
    hand = hand.apply(Action(3, Move.CALL))
    assert hand.legal == LegalActions(0, 5, None, None)


def test_distinct_main_and_side_pot_winners_and_uncalled_chips():
    # Clockwise from seat 1: KK, QQ, AA. The short stack wins the main pot.
    deck = rigged_deck("Kh Qh Ah Kd Qd Ad 9s 2c 3s 7h Ts 8c Js 4d")
    hand = start_hand(Table((10, 20, 50)), deck=deck)
    hand = hand.apply(Action(0, Move.RAISE_TO, 10))
    hand = hand.apply(Action(1, Move.RAISE_TO, 20))
    # No raising into an empty side pot.
    assert hand.legal == LegalActions(2, 18, None, None)
    hand = hand.apply(Action(2, Move.CALL))
    assert hand.stacks == (30, 20, 30)
    assert [(pot.amount, pot.winners) for pot in hand.result.pots] == [(30, (0,)), (20, (1,))]

    hand = start_hand(Table((50, 20, 10)), deck=deck)
    hand = hand.apply(Action(0, Move.RAISE_TO, 50))
    hand = hand.apply(Action(1, Move.CALL)).apply(Action(2, Move.CALL))
    assert hand.result.refunds == (30, 0, 0)
    assert hand.result.winnings == (50, 0, 0)


def test_folded_money_stays_in_tied_pot_odd_chip_left_of_button():
    deck = rigged_deck("2c 3c 4c 2d 3d 4d 5s Ah Kh Qh Ts Jh Js Th")
    hand = start_hand(Table((10, 10, 10)), deck=deck)
    hand = hand.apply(Action(0, Move.RAISE_TO, 10))
    hand = hand.apply(Action(1, Move.FOLD)).apply(Action(2, Move.CALL))
    assert len(hand.result.pots) == 1
    assert hand.result.pots[0].winners == (2, 0)
    assert hand.stacks == (10, 9, 11)


def test_three_layers_of_eligibility():
    deck = rigged_deck("Qh Jh Ah Kh Qd Jd Ad Kd 9s 2c 3s 7h Ts 8c Js 4d")
    hand = replay(
        Table((10, 15, 20, 5)),
        deck,
        [
            Action(3, Move.RAISE_TO, 5),
            Action(0, Move.RAISE_TO, 10),
            Action(1, Move.RAISE_TO, 15),
            Action(2, Move.CALL),
        ],
    )
    assert [pot.eligible for pot in hand.result.pots] == [(0, 1, 2, 3), (0, 1, 2), (1, 2)]
    assert hand.result.winnings == (15, 10, 0, 20)
    assert hand.stacks == (15, 10, 5, 20)


def test_short_opening_all_in_after_check():
    hand = replay(
        Table((100, 100, 3)),
        FULL_DECK,
        [
            Action(0, Move.CALL),
            Action(1, Move.CALL),
            Action(2, Move.CHECK),
            Action(1, Move.CHECK),
        ],
    )
    assert hand.legal == LegalActions(2, 0, 1, 1)
    hand = hand.apply(Action(2, Move.RAISE_TO, 1))
    assert hand.legal == LegalActions(0, 1, 3, 98)
    hand = hand.apply(Action(0, Move.CALL))
    assert hand.legal == LegalActions(1, 1, None, None)
    hand = hand.apply(Action(1, Move.CALL))
    assert hand.street is Street.TURN
    assert hand.legal == LegalActions(1, 0, 2, 97)


def test_observation_is_invariant_to_hidden_cards_and_future_board():
    table = Table((40, 40))
    changed = list(FULL_DECK)
    changed[0], changed[9] = changed[9], changed[0]
    actions = [Action(0, Move.CALL), Action(1, Move.CHECK)]
    a = replay(table, FULL_DECK, actions)
    b = replay(table, changed, actions)
    assert a.observe(0) == b.observe(0)
    assert a.observe(1) != b.observe(1)
    assert not hasattr(a.observe(0), "deck")
    with pytest.raises(ValueError):
        a.observe(-1)
