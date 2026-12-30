import json
from collections import Counter
from io import StringIO
from statistics import fmean

import pytest

from experiments.run import run
from experiments.study import TABLE, Settings, duplicate_deals, paired_bootstrap
from pokernight.engine import Action, Move, parse_cards, replay
from pokernight.training.agents import BASELINES


def test_duplicate_seatings_logs_and_scores():
    settings = Settings(groups=4)
    log = StringIO()
    scores = duplicate_deals(settings, log)
    repeat = StringIO()
    assert duplicate_deals(settings, repeat) == scores
    assert repeat.getvalue() == log.getvalue()
    hands = [json.loads(line) for line in log.getvalue().splitlines()]
    assert len(hands) == 24
    for group, scores_by_agent in enumerate(scores):
        rows = [row for row in hands if row["group"] == group]
        assert len({row["deck"] for row in rows}) == 1
        assert len({tuple(row["seats"]) for row in rows}) == 6
        for seat in range(3):
            assert Counter(row["seats"][seat] for row in rows) == dict.fromkeys(BASELINES, 2)
        totals = dict.fromkeys(BASELINES, 0)
        for row in rows:
            actions = [Action(a["seat"], Move(a["move"]), a["target"]) for a in row["actions"]]
            hand = replay(TABLE, parse_cards(row["deck"]), actions)
            assert hand.result is not None
            assert list(hand.stacks) == row["final_stacks"]
            for i, name in enumerate(row["seats"]):
                totals[name] += hand.stacks[i] - 200
        assert sum(totals.values()) == 0
        for name in BASELINES:
            assert scores_by_agent[name] == pytest.approx(totals[name] / 2 / 6 * 100)


def test_paired_resampling_preserves_perfectly_correlated_difference():
    rows = [{"a": x, "b": x - 5} for x in (-40, 20, 80, 200)]
    stats = paired_bootstrap(rows, resamples=200, seed=1)
    assert stats == paired_bootstrap(rows, resamples=200, seed=1)
    assert stats["a"]["bb_per_100"] == 65
    assert stats["a"]["interval95"][0] < 65 < stats["a"]["interval95"][1]
    assert stats["a - b"] == {"bb_per_100": 5, "interval95": (5, 5)}


def test_coverage_and_errors_reconstruct_from_logs(tmp_path):
    config = Settings(groups=2, trials=5, sample_sizes=(10, 20), resamples=20)
    run(config, tmp_path)
    summary = json.loads((tmp_path / "summary.json").read_text())
    trials = [json.loads(line) for line in (tmp_path / "equity.jsonl").read_text().splitlines()]
    assert summary["hands"] == 12
    assert len({r["seed"] for r in trials}) == 20
    for name, case in summary["equity"].items():
        truth = case["exact"]["equity"]
        for row in case["trials"]:
            draws = [r for r in trials if r["case"] == name and r["samples"] == row["samples"]]
            assert len(draws) == config.trials
            covered = [r["interval95"][0] <= truth <= r["interval95"][1] for r in draws]
            assert fmean(covered) == row["coverage"]
            assert fmean(abs(r["equity"] - truth) for r in draws) == row["mean_absolute_error"]
