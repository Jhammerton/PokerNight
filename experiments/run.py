"""Generate a local report with replayable logs. Run via python -m experiments.run."""

import argparse
import hashlib
import json
import platform
import subprocess
from dataclasses import asdict
from pathlib import Path

from .study import SEATINGS, TABLE, Settings, calibration, duplicate_deals, paired_bootstrap

ROOT = Path(__file__).resolve().parents[1]


def provenance() -> dict:
    digest = hashlib.sha256()
    paths = [
        *ROOT.glob("src/pokernight/**/*.py"),
        *ROOT.glob("experiments/*.py"),
        ROOT / "pyproject.toml",
        ROOT / "experiments/requirements.txt",
    ]
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_text(encoding="utf-8").encode())
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        head = None
    return {
        "base_commit": head,
        "source_sha256": digest.hexdigest(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu": platform.processor() or platform.machine(),
    }


def run(settings: Settings, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    metadata = provenance()
    with (output / "equity.jsonl").open("w", encoding="utf-8") as trials:
        equity = calibration(settings, trials)
    with (output / "hands.jsonl").open("w", encoding="utf-8") as hands:
        groups = duplicate_deals(settings, hands)
    scores = paired_bootstrap(groups, resamples=settings.resamples, seed=settings.bootstrap_seed)
    summary = {
        "provenance": metadata,
        "settings": asdict(settings),
        "table": asdict(TABLE),
        "hands": len(groups) * len(SEATINGS),
        "scores": scores,
        "equity": equity,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="Small smoke test for the pipeline")
    parser.add_argument("--out", type=Path, help="Directory for generated files")
    args = parser.parse_args()
    settings = Settings()
    if args.quick:
        settings = Settings(sample_sizes=(16, 64), trials=3, groups=10, resamples=100)
    output = args.out or Path("runs/smoke" if args.quick else "runs/baselines")
    from .report import write_report

    summary = run(settings, output)
    write_report(summary, output)
    print(f"Report saved to {(output / 'README.md').resolve()}")


if __name__ == "__main__":
    main()
