"""Training tests run in the dedicated CPU job and skip in the base engine environment."""

import csv
import hashlib
from collections import Counter
from io import StringIO
from random import Random

import pytest

from pokernight.engine import Action, Move, start_hand
from pokernight.training.heads_up import decision

torch = pytest.importorskip("torch")
from experiments import learning  # noqa: E402
from pokernight.training import reinforce as rl  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def cpu_threads():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    yield
    torch.set_num_threads(previous)


def test_logits_mask_illegal_raises_and_fold():
    model = rl.PolicyNet()
    base = start_hand(rl.TABLE, seed=1)
    for hand in [base.apply(Action(0, Move.CALL)), base.apply(Action(0, Move.RAISE_TO, 40))]:
        state = decision(hand.observe(1))
        mask = torch.tensor(state.mask)
        probabilities = model(torch.tensor(state.features), mask).softmax(dim=0)
        assert torch.all(probabilities[~mask] == 0)
        assert torch.all(probabilities[mask] > 0)
        assert probabilities.sum().item() == pytest.approx(1.0)


def test_repeatable_updates_do_not_mutate_checkpoint():
    before = torch.random.get_rng_state()
    snapshots = rl.self_play(123, False, (0, 128))
    _, start = next(snapshots)
    original = [p.clone() for p in start.parameters()]
    _, end = next(snapshots)
    assert torch.equal(before, torch.random.get_rng_state())
    assert all(torch.equal(x, y) for x, y in zip(original, start.parameters(), strict=True))
    assert not any(p.requires_grad for p in end.parameters())
    assert all(torch.isfinite(p).all() for p in end.parameters())
    assert any(not torch.equal(a, b) for a, b in zip(original, end.parameters(), strict=True))
    _, replicate = next(rl.self_play(123, False, (128,)))
    assert all(
        torch.equal(a, b) for a, b in zip(end.parameters(), replicate.parameters(), strict=True)
    )


def test_player_load_and_evaluation_match_log(tmp_path):
    config = learning.Settings(seeds=(9, 10), checkpoints=(64,), deals=5)
    trial = learning._trial((9, True, config, tmp_path))
    path = tmp_path / "shove_only-9-64.pt"
    record = trial["records"][0]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
    player = rl.load_player(path)
    assert player.shove_only
    hand = start_hand(rl.TABLE, seed=3)
    assert player(hand.observe(0), Random(100)) in (
        Action(0, Move.CALL),
        Action(0, Move.FOLD),
        Action(0, Move.RAISE_TO, 40),
    )
    stream = StringIO()
    assert learning.evaluate(player, config.deals, csv.writer(stream)) == record["opponents"]
    with path.with_suffix(".csv").open() as file:
        rows = list(csv.DictReader(file))
    for name in learning.OPPONENTS:
        games = [row for row in rows if row["opponent"] == name]
        assert Counter(row["seat"] for row in games) == {"0": 5, "1": 5}
        assert len({(row["seat"], row["deal"]) for row in games}) == 10
        score = sum(int(r["net_chips"]) for r in games) / 2 * 100 / len(games)
        assert score == record["opponents"][name]["bb100"]


def test_disjoint_deck_seeds(monkeypatch):
    seen = set()
    shuffle = rl.shuffled_deck

    def track(seed):
        seen.add(seed)
        return shuffle(seed)

    monkeypatch.setattr(rl, "shuffled_deck", track)
    _, model = next(rl.self_play(1, False, (64,)))
    assert len(seen) == 64 and min(seen) >= 2**32
    training = seen.copy()
    seen.clear()
    monkeypatch.setattr(learning, "shuffled_deck", track)
    learning.evaluate(rl.Player(model, False), 3, csv.writer(StringIO()))
    assert seen == {0, 1, 2} and seen.isdisjoint(training)


def test_settings_reject_overlap(tmp_path):
    with pytest.raises(ValueError):
        learning.run(learning.Settings(seeds=(0, 1)), tmp_path, 1)
    with pytest.raises(ValueError):
        next(rl.self_play(1, False, (65,)))
