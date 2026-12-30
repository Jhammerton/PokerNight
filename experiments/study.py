"""Controlled equity trials and duplicate-deal policy comparisons."""

import json
from dataclasses import asdict, dataclass
from itertools import combinations, permutations
from random import Random
from statistics import fmean, median, quantiles
from time import perf_counter
from typing import TextIO

from pokernight.engine import Table, parse_cards, shuffled_deck
from pokernight.equity import Scenario, estimate, exact
from pokernight.training.agents import BASELINES
from pokernight.training.simulation import play


@dataclass(frozen=True)
class Settings:
    sample_sizes: tuple[int, ...] = (32, 128, 512, 2048)
    trials: int = 100
    groups: int = 2000
    resamples: int = 3000
    equity_seed: int = 71203
    deck_seed: int = 27455
    policy_seed: int = 38812
    bootstrap_seed: int = 94506


CASES = {
    "Turn": Scenario(parse_cards("Kh Qh"), parse_cards("Jh Th 2c 3s"), (parse_cards("As Ad"),)),
    "River": Scenario(parse_cards("8h 7d"), parse_cards("Kc 7s 4d 2h 2c")),
}
TABLE = Table((200, 200, 200))
SEATINGS = tuple(permutations(BASELINES))


def calibration(settings: Settings, log: TextIO) -> dict:
    seeds = Random(settings.equity_seed)
    results = {}
    for name, scenario in CASES.items():
        start = perf_counter()
        truth = exact(scenario)
        exact_ms = (perf_counter() - start) * 1000
        rows = []
        for samples in settings.sample_sizes:
            times = []
            errors = []
            covered = 0
            for _ in range(settings.trials):
                seed = seeds.getrandbits(64)
                start = perf_counter()
                result = estimate(scenario, samples=samples, seed=seed)
                elapsed = (perf_counter() - start) * 1000
                times.append(elapsed)
                errors.append(abs(result.equity - truth.equity))
                low, high = result.interval95
                covered += low <= truth.equity <= high
                log.write(json.dumps({"case": name, "ms": elapsed, **asdict(result)}) + "\n")
            rows.append(
                {
                    "samples": samples,
                    "mean_absolute_error": fmean(errors),
                    "median_ms": median(times),
                    "coverage": covered / settings.trials,
                }
            )
        results[name] = {
            "scenario": asdict(scenario),
            "exact": asdict(truth),
            "exact_ms": exact_ms,
            "trials": rows,
        }
    return results


def duplicate_deals(settings: Settings, log: TextIO) -> list[dict[str, float]]:
    """Each row is a paired vector of bb/100 scores averaged across all six seatings."""
    decks = Random(settings.deck_seed)
    policies = Random(settings.policy_seed)
    rows = []
    for group in range(settings.groups):
        deck = shuffled_deck(decks.getrandbits(64))
        totals = dict.fromkeys(BASELINES, 0)
        for seats in SEATINGS:
            seeds = [policies.getrandbits(64) for _ in seats]
            hand = play(TABLE, deck, [BASELINES[name] for name in seats], seeds)
            for seat, name in enumerate(seats):
                totals[name] += hand.stacks[seat] - TABLE.stacks[seat]
            record = {
                "group": group,
                "deck": " ".join(map(str, deck)),
                "seats": seats,
                "policy_seeds": seeds,
                "actions": [asdict(a) for a in hand.history],
                "final_stacks": hand.stacks,
            }
            log.write(json.dumps(record) + "\n")
        if sum(totals.values()) != 0:
            raise RuntimeError(f"Chip imbalance in group {group}")
        rows.append(
            {
                name: 100 * delta / (len(SEATINGS) * TABLE.big_blind)
                for name, delta in totals.items()
            }
        )
    return rows


def paired_bootstrap(rows: list[dict[str, float]], *, resamples: int, seed: int) -> dict:
    """Resample whole deals, preserving dependence across seats and players."""
    names = tuple(rows[0])
    pairs = tuple(combinations(names, 2))
    rng = Random(seed)

    def scores(group):
        means = {name: fmean(row[name] for row in group) for name in names}
        for a, b in pairs:
            means[f"{a} - {b}"] = means[a] - means[b]
        return means

    observed = scores(rows)
    distributions = {key: [] for key in observed}
    for _ in range(resamples):
        sample = rng.choices(rows, k=len(rows))
        for key, value in scores(sample).items():
            distributions[key].append(value)
    stats = {}
    for key, value in observed.items():
        cuts = quantiles(distributions[key], n=40, method="inclusive")
        stats[key] = {"bb_per_100": value, "interval95": (cuts[0], cuts[-1])}
    return stats
