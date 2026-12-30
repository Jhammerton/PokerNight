import json
from math import comb, sqrt
from random import Random

import pytest

from pokernight.engine import parse_cards
from pokernight.equity import Scenario, estimate, exact
from pokernight.equity.__main__ import main
from pokernight.equity.calculator import _draw

TURN = Scenario(parse_cards("Kh Qh"), parse_cards("Jh Th 2c 3s"), (parse_cards("As Ad"),))
RIVER = Scenario(parse_cards("2s 3s"), parse_cards("Ah Kh Qh Jh 9h"))


def test_known_turn_has_thirteen_outs():
    result = exact(TURN)
    # Nine hearts, three other nines, and the unblocked ace of clubs.
    assert (result.wins, result.losses, result.ties) == (13, 31, 0)
    assert result.samples == TURN.outcomes == 44
    assert result.equity == 13 / 44
    assert result.interval95 == (result.equity, result.equity)
    assert result.standard_error == 0 and result.seed is None


def test_one_unknown_hand_on_river():
    result = exact(RIVER)
    # The board plays unless the opponent holds Th alongside one of 44 other cards.
    assert result.samples == comb(45, 2)
    assert result.losses == 44
    assert result.ties == result.samples - 44
    assert result.equity == (result.samples - 44) / (2 * result.samples)


def test_split_only_among_winners_and_multiple_known_hands():
    board = parse_cards("Ks Kd Js Jd 7h")
    scenario = Scenario(
        parse_cards("As 2c"),
        board,
        (parse_cards("Ac 3c"), parse_cards("Ah 5s"), parse_cards("Qs 9h")),
    )
    assert exact(scenario).equity == 1 / 3
    sampled = estimate(scenario, samples=50, seed=0)
    assert sampled.ties == 50 and sampled.wins == sampled.losses == 0
    assert sampled.equity == pytest.approx(1 / 3)
    assert sampled.interval95[0] < sampled.equity < sampled.interval95[1]


def test_multiple_unknown_seats_and_fixed_blockers():
    scenario = Scenario(
        parse_cards("Ad Ac"), parse_cards("2h 3s 4d"), (None, parse_cards("Ks Qc"), None)
    )
    assert scenario.outcomes == comb(45, 2) * comb(43, 2) * comb(41, 2)
    for board, hands in _draw(scenario, 100, Random(9)):
        assert board[:3] == scenario.board
        assert len(hands) == 2
        assert len(set(scenario.visible + board[3:] + hands[0] + hands[1])) == 13
    assert 0 < estimate(scenario, samples=100, seed=8).equity < 1


def test_guard_large_enumerations_before_scoring():
    preflop = Scenario(parse_cards("Ad As"))
    assert preflop.outcomes == comb(50, 5) * comb(45, 2)
    with pytest.raises(ValueError, match="exceed"):
        exact(preflop)
    with pytest.raises(ValueError):
        exact(TURN, max_outcomes=43)


def test_reproducible_sampling_and_uncertainty():
    result = estimate(TURN, samples=4096, seed=23)
    assert result == estimate(TURN, samples=4096, seed=23)
    assert result.wins != estimate(TURN, samples=4096, seed=24).wins
    assert result.wins + result.losses == result.samples
    assert abs(result.equity - exact(TURN).equity) < 0.03
    assert result.standard_error == pytest.approx(sqrt(result.equity * (1 - result.equity) / 4095))
    assert result.interval95[0] < 13 / 44 < result.interval95[1]


def test_river_sampling_matches_fractional_equity():
    result = estimate(RIVER, samples=1200, seed=12)
    assert result.equity == result.ties / 2400
    assert abs(result.equity - exact(RIVER).equity) < 0.02


@pytest.mark.parametrize(
    ("hero", "board", "opponents"),
    [
        ("Ad", "", (None,)),
        ("Ad As", "Ac", (None,)),
        ("Ad As", "", ()),
        ("Ad As", "", (None,) * 9),
        ("Ad As", "", (parse_cards("Kd"),)),
        ("Ad As", "Ad 2s 3s", (None,)),
        ("Ad As", "", (parse_cards("As 2s"),)),
        ("Ad As", "", (parse_cards("2h 3c"),) * 2),
    ],
)
def test_invalid_scenarios(hero, board, opponents):
    with pytest.raises(ValueError):
        Scenario(parse_cards(hero), parse_cards(board), opponents)


@pytest.mark.parametrize(("samples", "seed"), [(0, 0), (1, 0), (2.5, 0), (10, None), (8, True)])
def test_invalid_samples(samples, seed):
    with pytest.raises(ValueError):
        estimate(TURN, samples=samples, seed=seed)


def test_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        ["equity", "--hero", "Kh Qh", "--board", "Jh Th 2c 3s", "--opponent", "As Ad", "--exact"],
    )
    main()
    assert json.loads(capsys.readouterr().out)["wins"] == 13
