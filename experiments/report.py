"""Compact Markdown report and headless plots for the benchmark."""

from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, ScalarFormatter


def plot_errors(summary: dict, path: Path) -> None:
    fig = Figure(figsize=(10, 4.6), layout="constrained", facecolor="white")
    axes = fig.subplots(1, 2, sharey=True)
    fig.suptitle("Equity error versus simulation time", fontsize=16, weight="bold", color="#162c45")
    for ax, (name, case), color in zip(
        axes, summary["equity"].items(), ["#06746b", "#3157a8"], strict=True
    ):
        rows = case["trials"]
        x = [row["median_ms"] for row in rows]
        y = [100 * row["mean_absolute_error"] for row in rows]
        ax.set_title(
            f"{name}  /  {case['exact']['samples']:,} possible outcomes", color=color, pad=12
        )
        ax.plot(x, y, color=color, marker="o", markersize=8, markeredgecolor="white", linewidth=2)
        for i, row in enumerate(rows):
            rightmost = x[i] == max(x)
            ax.annotate(
                f"n={row['samples']:,}",
                (x[i], y[i]),
                xytext=(-5 if rightmost else 5, 9),
                textcoords="offset points",
                ha="right" if rightmost else "left",
                fontsize=9,
                color=color,
            )
        ax.set_xlabel("Median time per estimate (ms)", labelpad=9)
        ax.margins(x=0.1, y=0.22)
        ax.set_ylim(bottom=0)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7, colors="#46586a")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.xaxis.set_major_formatter(ScalarFormatter(useOffset=False))
        ax.grid(axis="y", color="#dce4eb")
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Mean absolute error (percentage points)", labelpad=9)
    fig.savefig(path, dpi=160)


def write_report(summary: dict, output: Path) -> None:
    plot_errors(summary, output / "accuracy.png")
    settings = summary["settings"]
    lines = [
        "# PokerNight baseline results",
        "",
        f"{summary['hands']:,} simulated hands across {settings['groups']:,} independent deals. "
        "Each deal was played with every seating of the three policies and fresh 100 BB stacks.",
        "",
        "## Net big blinds per 100 hands",
        "",
        "| Policy or paired difference | bb/100 | 95% bootstrap interval |",
        "| --- | ---: | ---: |",
    ]
    for label, row in summary["scores"].items():
        lo, hi = row["interval95"]
        lines.append(f"| {label} | {row['bb_per_100']:+.2f} | [{lo:+.2f}, {hi:+.2f}] |")
    lines.extend(
        [
            "",
            f"Intervals use {settings['resamples']:,} bootstrap samples of whole deals. "
            "Differences compare the two policies at the same three-player table. "
            "They do not estimate heads-up win rates.",
            "",
            "## Equity checks",
            "",
            f"Each point summarizes {settings['trials']} independently seeded estimates. "
            "Coverage counts how often the 95% Hoeffding interval contains exact equity.",
            "",
            "![Mean absolute error against median runtime for both fixtures](accuracy.png)",
        ]
    )
    for name, case in summary["equity"].items():
        truth = case["exact"]
        lines.extend(
            [
                "",
                f"### {name}",
                "",
                f"Exact equity was {truth['equity']:.4%} over {truth['samples']:,} outcomes "
                f"({truth['wins']} wins, {truth['ties']} ties, {truth['losses']} losses). "
                f"One enumeration took {case['exact_ms']:.2f} ms.",
                "",
                "| Samples | Mean absolute error (pp) | Median ms | Coverage |",
                "| ---: | ---: | ---: | ---: |",
            ]
        )
        for row in case["trials"]:
            lines.append(
                f"| {row['samples']:,} | {100 * row['mean_absolute_error']:.3f} "
                f"| {row['median_ms']:.2f} | {row['coverage']:.1%} |"
            )
    lines.extend(
        [
            "",
            "Timing varies by machine. See [summary.json](summary.json) for inputs, "
            "environment and seeds. The source digest identifies the files used for this run.",
        ]
    )
    (output / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
