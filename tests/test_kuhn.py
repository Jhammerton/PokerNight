import pytest

from pokernight.training.kuhn import GAME_VALUE, KEYS, exploitability, train, value


def test_known_equilibrium_and_uniform_response():
    # Equilibrium with K always opening and J bluffing one third of the time.
    equilibrium = {key: 0.0 for key in KEYS}
    equilibrium.update(
        {
            ("J", ""): 1 / 3,
            ("K", ""): 1,
            ("Q", "pb"): 2 / 3,
            ("K", "pb"): 1,
            ("J", "p"): 1 / 3,
            ("K", "p"): 1,
            ("Q", "b"): 1 / 3,
            ("K", "b"): 1,
        }
    )
    assert value(equilibrium) == pytest.approx(GAME_VALUE)
    assert exploitability(equilibrium) == pytest.approx(0)
    uniform = dict.fromkeys(KEYS, 0.5)
    assert value(uniform) == pytest.approx(1 / 8)
    assert exploitability(uniform) == pytest.approx(11 / 24)


def test_full_tree_cfr_converges():
    start, end = train((1, 2000))
    assert len(end.average) == 12
    assert all(0 <= p <= 1 for p in end.average.values())
    assert end.value == pytest.approx(GAME_VALUE, abs=0.002)
    assert end.exploitability < 0.015 < start.exploitability


def test_unordered_checkpoints_rejected():
    with pytest.raises(ValueError):
        list(train((10, 1)))
