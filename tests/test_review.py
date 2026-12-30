import json
import math
from pathlib import Path

import pytest

from examples.export_hand import example
from pokernight.engine import Table, start_hand
from pokernight.review.export import export_hand
from pokernight.review.policy import probabilities

analysis = pytest.importorskip("pokernight.review.analysis")
History = analysis.History
analyze = analysis.analyze
FIXTURE = Path("web/public/example-hand.json")


def history(**changes):
    return History.model_validate(json.loads(FIXTURE.read_text()) | changes)


def test_fixture_matches_simulator_and_prices_call():
    hand = example()
    assert json.loads(json.dumps(export_hand(hand, 0, "Hearts on the river"))) == json.loads(
        FIXTURE.read_text()
    )
    report = analyze(history())
    assert report.final_stacks == list(hand.stacks) == [80, 0]
    assert report.pot == 80 and report.net == 40
    flop = report.steps[3]
    assert flop.board == ["Jh", "Th", "2c"] and flop.pot == 18
    assert flop.metrics.threshold == 0.25 and flop.metrics.call == 6
    assert flop.metrics.checkdown_ev == pytest.approx(24 * flop.metrics.equity.equity - 6)
    assert math.isclose(sum(f.probability for f in flop.metrics.distribution), 1)
    river = report.steps[7].metrics
    assert river.threshold is None
    assert river.equity.samples == 990 and river.equity.seed is None
    assert river.equity.equity == 1


def test_hidden_hands_and_future_cards_cannot_leak():
    reference = analyze(history())
    missed = analyze(history(board="Jh Th 2c 3s 5d", final_stacks=None))
    assert missed.net == -40
    assert missed.steps[:6] == reference.steps[:6]
    hidden = analyze(history(holes=["Kh Qh", None], final_stacks=None))
    assert hidden.holes[1] == [] and hidden.final_stacks is None and hidden.net is None
    assert hidden.steps == reference.steps


def test_partial_history_fold_and_capped_all_in():
    result = analyze(
        history(
            holes=["Kh Qh", None],
            board="",
            actions=[{"seat": 0, "move": "fold"}],
            final_stacks=None,
        )
    )
    assert result.final_stacks == [39, 41] and result.pot == 2 and result.net == -1
    short = analyze(
        history(
            stacks=[40, 8],
            hero=1,
            actions=[{"seat": 0, "move": "raise_to", "target": 40}, {"seat": 1, "move": "call"}],
            final_stacks=None,
        )
    )
    assert short.pot == 16 and short.steps[1].metrics.threshold == 6 / 16
    assert short.final_stacks == [48, 0]


def test_multiway_side_pots_do_not_get_single_call_value():
    record = history(
        stacks=[4, 10, 10],
        hero=2,
        holes=[None, None, "Kh Qh"],
        actions=[
            {"seat": 0, "move": "raise_to", "target": 4},
            {"seat": 1, "move": "raise_to", "target": 10},
            {"seat": 2, "move": "call"},
        ],
        final_stacks=None,
    )
    report = analyze(record)
    metrics = report.steps[2].metrics
    assert report.pot == 24 and report.net is None
    assert metrics.opponents == 2 and not metrics.distribution
    assert metrics.checkdown_ev is None and metrics.threshold is None


@pytest.mark.parametrize(
    "changes",
    [
        {"actions": []},
        {"actions": [{"seat": 1, "move": "call"}]},
        {"board": "Jh Th 2c 3s"},
        {"holes": ["Kh Qh", "As Kh"]},
        {"holes": [None, "As Ad"]},
        {"board": "Jh Th 2c 3s Kh"},
        {"final_stacks": [0, 80]},
        {"actions": [{"seat": 0, "move": "raise_to", "target": 3}]},
        {"holes": ["Kh Qh", "As"]},
        {"button": 2},
    ],
)
def test_bad_records_rejected_before_estimation(monkeypatch, changes):
    monkeypatch.setattr(
        analysis, "estimate", lambda *a, **k: pytest.fail("Incomplete hand reached estimator")
    )
    with pytest.raises(ValueError):
        analyze(history(**changes))


def test_export_rejects_play_in_progress():
    with pytest.raises(ValueError):
        export_hand(start_hand(Table((50, 50)), seed=2), 0)


def test_portable_probabilities_match_original_torch_network():
    torch = pytest.importorskip("torch")
    from pokernight.training.heads_up import decision
    from pokernight.training.reinforce import PolicyNet

    data = json.loads(Path("src/pokernight/review/full-101.json").read_text())
    report = json.loads(Path("experiments/selfplay/learning.json").read_text())
    job = next(t for t in report["trials"] if t["seed"] == 101 and t["variant"] == "full")
    assert data["sha256"] == job["records"][-1]["sha256"]
    net = PolicyNet()
    weights = {}
    for i, layer in enumerate(data["layers"]):
        weights[f"network.{2 * i}.weight"] = torch.tensor(layer["weights"])
        weights[f"network.{2 * i}.bias"] = torch.tensor(layer["bias"])
    net.load_state_dict(weights)
    fixture = example()
    state = start_hand(fixture.table, deck=fixture.deck)
    for action in fixture.history:
        view = state.observe(state.actor)
        obs = decision(view)
        probs = net(torch.tensor(obs.features), torch.tensor(obs.mask)).softmax(-1).tolist()
        assert [p for _, p in probabilities(view)] == pytest.approx(
            [p for p, allowed in zip(probs, obs.mask, strict=True) if allowed], abs=1e-6
        )
        state = state.apply(action)
