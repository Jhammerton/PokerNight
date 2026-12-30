"""Render a compact, offline report from a completed training experiment."""

from pathlib import Path
from statistics import fmean, stdev

from matplotlib.figure import Figure

VARIANTS = {"full": "Three raise sizes", "shove_only": "All-in raises only"}


def _figure(report: dict, output: Path):
    fig = Figure(figsize=(11, 4.6), layout="constrained", facecolor="white")
    left, right = fig.subplots(1, 2)
    points = report["kuhn"]
    left.loglog(
        [row["iterations"] for row in points],
        [row["exploitability"] for row in points],
        marker="o",
        color="#3157a8",
        linewidth=2,
    )
    left.set_title("Kuhn poker  /  Average strategy", pad=14)
    left.set_ylabel("Exploitability (chips per hand)")
    left.set_xlabel("Full-tree CFR iterations")
    xs = [row["hands"] for row in report["curve"]]
    right.axhline(0, color="#5b6670", linewidth=1)
    for (variant, label), color in zip(VARIANTS.items(), ["#00756b", "#b65323"], strict=True):
        values = [row[variant] for row in report["curve"]]
        ys = [v["mean"] for v in values]
        right.plot(xs, ys, marker="o", linewidth=2, label=label, color=color)
        right.fill_between(
            xs,
            [x["mean"] - x["sd"] for x in values],
            [x["mean"] + x["sd"] for x in values],
            alpha=0.13,
            color=color,
        )
    right.set_xticks(xs)
    right.set_title("Heads-up Hold'em  /  Mean ± 1 seed SD", pad=14)
    right.set_ylabel("Return against five opponents (bb/100)")
    right.set_xlabel("Self-play hands per training run")
    right.legend(frameon=False, fontsize=9)
    for ax in (left, right):
        ax.grid(axis="y", color="#dce4eb")
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6, colors="#46586a")
    fig.savefig(output / "curves.png", dpi=150)


def render(report: dict, output: Path):
    _figure(report, output)
    cfg = report["settings"]
    n = len(cfg["seeds"])
    last = report["kuhn"][-1]
    jobs = report["trials"]
    cpu = sum(job["cpu_seconds"] for job in jobs)
    train = len(jobs) * cfg["checkpoints"][-1]
    opponents = list(jobs[0]["records"][0]["opponents"])
    test = len(jobs) * len(cfg["checkpoints"]) * len(opponents) * cfg["deals"] * 2
    lines = [
        "# Self-play and game theory results",
        "",
        "![Kuhn exploitability and heads-up policy returns over training](curves.png)",
        "",
        "## Kuhn poker",
        "",
        f"After {last['iterations']:,} full-tree iterations, player zero earned "
        f"{last['value']:.6f} chips per hand under the average profile. "
        f"The game value is {report['kuhn_value']:.6f}. "
        f"Exploitability was {last['exploitability']:.6f} chips per hand.",
        "",
        "## Heads-up Hold'em",
        "",
        f"Each policy faced {len(opponents)} opponents on {cfg['deals']:,} deals in both seats. "
        f"Cells show mean ± sample standard deviation over {n} training seeds, in bb/100. "
        "The final column pairs the two variants within each seed.",
        "",
        "| Training hands | Three sizes | All-in raises only | Three sizes minus all-in only |",
        "| ---: | ---: | ---: | ---: |",
    ]
    for row in report["curve"]:
        cells = [
            f"{row[key]['mean']:+.1f} ± {row[key]['sd']:.1f}"
            for key in (*VARIANTS, "paired_difference")
        ]
        lines.append(f"| {row['hands']:,} | " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "### Final checkpoint by opponent",
            "",
            "| Opponent | Three sizes | All-in raises only |",
            "| --- | ---: | ---: |",
        ]
    )
    for name in opponents:
        cells = []
        for key in VARIANTS:
            values = [
                job["records"][-1]["opponents"][name]["bb100"]
                for job in jobs
                if job["variant"] == key
            ]
            cells.append(f"{fmean(values):+.1f} ± {stdev(values):.1f}")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "## Compute and interpretation",
            "",
            f"{train:,} training hands and {test:,} evaluation hands took "
            f"{report['elapsed_seconds']:.1f} seconds elapsed with {report['workers']} worker(s). "
            f"Hold'em used {cpu:.1f} CPU seconds total. Each worker used one Torch thread.",
            "",
            "Kuhn exploitability uses exact best responses. Hold'em scores are empirical against "
            "this opponent set. The shaded bands measure training-seed variation on shared deals. "
            "They exclude uncertainty from drawing a different evaluation set.",
            "",
            "[Inputs, per-seed results, strategies and checkpoint digests](learning.json)",
        ]
    )
    (output / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
