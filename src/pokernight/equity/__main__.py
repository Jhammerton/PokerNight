"""Command-line entry point for offline equity experiments."""

from argparse import ArgumentParser
from dataclasses import asdict
from json import dumps
from time import perf_counter

from pokernight.engine import parse_cards

from .calculator import Scenario, estimate, exact


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--hero", required=True, help='Two cards, e.g. "As Ks"')
    parser.add_argument("--board", default="", help="Zero, three, four or five visible cards")
    parser.add_argument(
        "--opponent", action="append", help='Repeat for each seat. Use "?" for random'
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--exact", action="store_true")
    mode.add_argument("--samples", type=int)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.exact and args.seed is not None:
        parser.error("Exact enumeration uses no seed")
    try:
        scenario = Scenario(
            parse_cards(args.hero),
            parse_cards(args.board),
            tuple(None if h == "?" else parse_cards(h) for h in args.opponent or ["?"]),
        )
        start = perf_counter()
        if args.exact:
            result = exact(scenario)
        else:
            result = estimate(
                scenario,
                samples=10_000 if args.samples is None else args.samples,
                seed=42 if args.seed is None else args.seed,
            )
        elapsed = perf_counter() - start
    except ValueError as exc:
        parser.error(str(exc))
    print(dumps({"outcomes": scenario.outcomes, **asdict(result), "seconds": elapsed}, indent=2))


if __name__ == "__main__":
    main()
