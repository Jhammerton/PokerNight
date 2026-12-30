"""Train an opening strategy selector and benchmark independent opponent sessions."""

import argparse
import csv
import json
from pathlib import Path
from random import Random
from statistics import fmean

import torch

from pokernight.engine import shuffled_deck, start_hand
from pokernight.review.policy import probabilities
from pokernight.training.adaptive import PLANS, Profile, choose, features
from pokernight.training.agents import BASELINES, check_call, random_legal, rule_based
from pokernight.training.reinforce import TABLE
from pokernight.training.simulation import play

from .learning import min_bet, pressure


def previous(view, rng):
    actions, weights = zip(*probabilities(view), strict=True)
    return rng.choices(actions, weights)[0]


def mixed(view, rng):
    return (pressure if rng.random() < 0.55 else check_call)(view, rng)


def cautious(view, rng):
    return (rule_based if rng.random() < 0.8 else random_legal)(view, rng)


def probe(view, rng):
    return (min_bet if rng.random() < 0.7 else rule_based)(view, rng)


TRAIN = {**BASELINES, "mixed": mixed, "cautious": cautious, "probe": probe}
HELD_OUT = {"min_bet": min_bet, "pressure": pressure, "self_play": previous}
TEST = {**HELD_OUT, **BASELINES}


def simulate(player, rival, seat, deck, seeds):
    players = (player, rival) if seat == 0 else (rival, player)
    return play(TABLE, deck, players, seeds)


def fit(rows, returns):
    x = torch.tensor(rows, dtype=torch.float64)
    y = torch.tensor(returns, dtype=torch.float64)
    penalty = 8 * torch.eye(x.shape[1], dtype=x.dtype)
    coefficients = torch.linalg.solve(x.T @ x + penalty, x.T @ y)
    return dict(zip(PLANS, coefficients.T.tolist(), strict=True))


def train(blocks):
    contexts, blind, returns = [], [], []
    for block in range(blocks):
        rng = Random(f"adaptive/train/{block}")
        rival = list(TRAIN.values())[block % len(TRAIN)]
        profile = Profile()
        for i in range(48):
            seat = i % 2
            deck = shuffled_deck(2**54 + 48 * block + i)
            seeds = [rng.getrandbits(64) for _ in range(2)]
            view = start_hand(TABLE, deck=deck).observe(seat)
            contexts.append(features(view, profile))
            blind.append(features(view, profile, False))
            hands = [simulate(plan, rival, seat, deck, seeds) for plan in PLANS.values()]
            returns.append([h.stacks[seat] - 40 for h in hands])
            # Only one exploratory trajectory contributes to public memory.
            profile = profile.update(rng.choice(hands).history, 1 - seat)
    return fit(contexts, returns), fit(blind, returns)


def evaluate(models, blocks, writer):
    results = {}
    for name, rival in TEST.items():
        scores = []
        for block in range(blocks):
            profiles = [[Profile(), Profile()] for _ in range(2)]
            totals = [0, 0, 0]
            for i in range(48):
                stream = i % 2
                seat = (i // 2 + stream) % 2
                memory = profiles[stream]
                deck = shuffled_deck(2**55 + block * 24 + i // 2)
                rng = Random(f"adaptive/test/{block}/{i}")
                seeds = [rng.getrandbits(64) for _ in range(2)]
                view = start_hand(TABLE, deck=deck).observe(seat)
                players = [
                    PLANS[choose(view, memory[k], model, k == 0)] for k, model in enumerate(models)
                ]
                gains = []
                for k, player in enumerate([*players, previous]):
                    hand = simulate(player, rival, seat, deck, seeds)
                    if k < 2:
                        memory[k] = memory[k].update(hand.history, 1 - seat)
                    gains.append(hand.stacks[seat] - 40)
                    totals[k] += gains[-1]
                writer.writerow([name, block, i, *gains])
            scores.append([v * 50 / 48 for v in totals])
        results[name] = scores
        print(name, [round(fmean(col), 1) for col in zip(*scores, strict=True)], flush=True)
    return results


def summarize(scores):
    rng = Random(811)
    adaptive, blind, old = zip(*scores, strict=True)
    result = dict(adaptive=fmean(adaptive), no_history=fmean(blind), self_play=fmean(old))
    for name, baseline in (("no_history", blind), ("self_play", old)):
        diff = [a - b for a, b in zip(adaptive, baseline, strict=True)]
        samples = sorted(fmean(rng.choices(diff, k=len(diff))) for _ in range(4000))
        result["vs_" + name] = dict(mean=fmean(diff), interval=[samples[100], samples[3899]])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    out = Path("runs/adaptive-smoke" if args.quick else "runs/adaptive")
    out.mkdir(parents=True, exist_ok=True)
    train_blocks, test_blocks = (6, 2) if args.quick else (240, 40)
    models = train(train_blocks)
    for label, model in zip(("adaptive", "no-history"), models, strict=True):
        (out / f"{label}.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf8")
    print("Training complete", flush=True)
    with (out / "hands.csv").open("w", newline="", encoding="utf8") as file:
        writer = csv.writer(file)
        writer.writerow(["opponent", "block", "index", "adaptive", "no_history", "self_play"])
        results = evaluate(models, test_blocks, writer)
    held_out = [results[name] for name in HELD_OUT]
    results["held_out"] = [
        [fmean(column) for column in zip(*rows, strict=True)]
        for rows in zip(*held_out, strict=True)
    ]
    report = {name: summarize(scores) for name, scores in results.items()}
    print(report["held_out"])
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
