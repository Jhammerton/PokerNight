"""Train on frozen self-play opponents, evaluate on paired unseen Hold'em deals."""

import argparse
import csv
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from random import Random
from statistics import fmean, stdev
from time import perf_counter, process_time

import torch

from pokernight.engine import Action, Move, Observation, shuffled_deck
from pokernight.training.agents import BASELINES, check_call
from pokernight.training.kuhn import GAME_VALUE, train
from pokernight.training.reinforce import TABLE, Player, self_play
from pokernight.training.simulation import play

from .run import provenance


@dataclass(frozen=True)
class Settings:
    seeds: tuple[int, ...] = (101, 202, 303)
    checkpoints: tuple[int, ...] = (0, 2048, 4096, 8192)
    deals: int = 384
    kuhn_steps: tuple[int, ...] = (1, 10, 100, 1000, 10_000)


def min_bet(view: Observation, rng: Random) -> Action:
    legal = view.legal
    if legal.min_raise_to and max(view.bets) <= view.table.big_blind:
        return Action(view.seat, Move.RAISE_TO, legal.min_raise_to)
    return check_call(view, rng)


def pressure(view: Observation, rng: Random) -> Action:
    if view.legal.max_raise_to is not None:
        return Action(view.seat, Move.RAISE_TO, view.legal.max_raise_to)
    return check_call(view, rng)


OPPONENTS = {**BASELINES, "min_bet": min_bet, "pressure": pressure}


def evaluate(player, deals, log):
    results = {}
    for name, rival in OPPONENTS.items():
        # Reuse both deck and player-specific action streams at every checkpoint.
        total = opens = shoves = folds = 0
        for group in range(deals):
            deck = shuffled_deck(group)
            for seat in (0, 1):
                players = (player, rival) if seat == 0 else (rival, player)
                streams = Random(f"evaluation/{name}/{group}/{seat}")
                hand = play(TABLE, deck, players, [streams.getrandbits(64) for _ in players])
                delta = hand.stacks[seat] - TABLE.stacks[seat]
                total += delta
                first = next((a for a in hand.history if a.seat == seat), None)
                if first is not None:
                    opens += 1
                    shoves += first.target == TABLE.stacks[seat]
                    folds += first.move == Move.FOLD
                log.writerow((name, group, seat, delta))
        results[name] = {
            "bb100": 100 * total / (2 * deals * TABLE.big_blind),
            "first_fold": folds / opens,
            "first_shove": shoves / opens,
        }
    return results


def _trial(task):
    seed, restricted, settings, folder = task
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    variant = "shove_only" if restricted else "full"
    label = f"{variant}-{seed}"
    snapshots = self_play(seed, restricted, settings.checkpoints)
    records = []
    cpu = process_time()
    for count in settings.checkpoints:
        started = perf_counter()
        step, model = next(snapshots)
        train_time = perf_counter() - started
        assert count == step
        path = folder / f"{label}-{step}.pt"
        torch.save({"state": model.state_dict(), "shove_only": restricted, "hands": step}, path)
        start = perf_counter()
        with path.with_suffix(".csv").open("w", encoding="utf-8", newline="") as log:
            writer = csv.writer(log)
            writer.writerow(["opponent", "deal", "seat", "net_chips"])
            metrics = evaluate(Player(model, restricted), settings.deals, writer)
        records.append(
            {
                "hands": step,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "train_seconds_since_previous": train_time,
                "evaluation_seconds": perf_counter() - start,
                "opponents": metrics,
                "mean_bb100": fmean(row["bb100"] for row in metrics.values()),
            }
        )
        print(f"{label} at {step} hands: {records[-1]['mean_bb100']:+.1f} bb/100", flush=True)
    return {
        "variant": variant,
        "seed": seed,
        "cpu_seconds": process_time() - cpu,
        "records": records,
    }


def aggregate(trials, settings):
    rows = []
    for i, step in enumerate(settings.checkpoints):
        scores = {}
        for variant in ("full", "shove_only"):
            selected = {t["seed"]: t["records"][i] for t in trials if t["variant"] == variant}
            scores[variant] = [selected[s]["mean_bb100"] for s in settings.seeds]
        scores["paired_difference"] = [
            a - b for a, b in zip(scores["full"], scores["shove_only"], strict=True)
        ]
        rows.append(
            {
                "hands": step,
                **{
                    name: {"mean": fmean(values), "sd": stdev(values)}
                    for name, values in scores.items()
                },
            }
        )
    return rows


def run(settings: Settings, folder: Path, workers: int) -> dict:
    if (
        len(set(settings.seeds)) != len(settings.seeds)
        or len(settings.seeds) < 2
        or min(settings.seeds) < 1
        or not 0 < settings.deals < 2**32
        or not settings.checkpoints
        or settings.checkpoints[-1] >= 2**32
    ):
        raise ValueError("Need distinct positive seeds and separate training and evaluation deals")
    folder.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    kuhn = []
    for solution in train(settings.kuhn_steps):
        kuhn.append(
            {
                "iterations": solution.iterations,
                "value": solution.value,
                "exploitability": solution.exploitability,
                "average": {
                    f"{card}/{history}": p for (card, history), p in solution.average.items()
                },
            }
        )
    tasks = [
        (s, restricted, settings, folder) for s in settings.seeds for restricted in (False, True)
    ]
    if workers == 1:
        trials = list(map(_trial, tasks))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            trials = list(pool.map(_trial, tasks))
    report = {
        "settings": asdict(settings),
        "table": asdict(TABLE),
        "workers": workers,
        "provenance": {**provenance(), "torch": torch.__version__},
        "elapsed_seconds": perf_counter() - start,
        "kuhn_value": GAME_VALUE,
        "kuhn": kuhn,
        "trials": trials,
        "curve": aggregate(trials, settings),
    }
    (folder / "learning.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    settings = Settings()
    if args.quick:
        settings = Settings(seeds=(101, 202), checkpoints=(0, 64), deals=4, kuhn_steps=(1, 100))
    path = args.out or Path("runs/learning-smoke" if args.quick else "runs/learning")
    report = run(settings, path, args.workers)
    from .learning_report import render

    render(report, path)


if __name__ == "__main__":
    main()
