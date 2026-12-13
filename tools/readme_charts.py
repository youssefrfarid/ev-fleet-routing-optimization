"""Render the eight benchmark panels for the README in light and dark themes.

Check the per-seed measurements against the published summary before writing either SVG.
"""

import csv
import math
import statistics
import sys
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.summarize_benchmark import NAMES, ORDER, PAPER_CASES, RESULTS_DIR, box_plots, load_runs


def validate(runs: dict) -> None:
    """Check the sample count, mean and sample standard deviation for every box."""
    boxes = {(case, NAMES[algo]): records for case, by_algo in runs.items() for algo, records in by_algo.items()}
    expected = {(case, NAMES[a]) for case in PAPER_CASES for a in ORDER if a != "rl" or case.startswith("double_")}
    if boxes.keys() != expected:
        raise ValueError(f"Unexpected or missing benchmark groups: {boxes.keys() ^ expected}")
    with (RESULTS_DIR / "summary.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            key = row["case"], row["algorithm"]
            records = boxes.pop(key)
            if set(records) != set(range(10)) or int(row["seeds"]) != 10:
                raise ValueError(f"{key}: expected seeds 0 through 9")
            values = [record["metrics"]["weighted"] for record in records.values()]
            for column, value in (
                ("weighted_mean", statistics.fmean(values)),
                ("weighted_sd", statistics.stdev(values)),
            ):
                if not math.isclose(value, float(row[column]), rel_tol=0, abs_tol=0.05):
                    raise ValueError(f"{key} {column}: calculated {value}, published {row[column]}")
    if boxes:
        raise ValueError(f"Missing summary rows: {list(boxes)}")


def main() -> None:
    """Render the verified benchmark with the paper's panel and algorithm ordering."""
    runs = load_runs()
    validate(runs)
    output = ROOT / "docs" / "figures"
    output.mkdir(parents=True, exist_ok=True)
    themes = {
        "light": ("#ffffff", "#1f2328", "#d0d7de", "#0969da"),
        "dark": ("#0d1117", "#e6edf3", "#30363d", "#58a6ff"),
    }
    for theme, (background, text, grid, accent) in themes.items():
        with plt.rc_context(
            {
                "font.family": "sans-serif",
                "font.sans-serif": ["DejaVu Sans", "sans-serif"],
                "svg.fonttype": "none",
                "svg.hashsalt": "weighted-by-case",
                "figure.facecolor": background,
                "axes.facecolor": background,
                "axes.edgecolor": grid,
                "text.color": text,
                "axes.labelcolor": text,
                "xtick.color": text,
                "ytick.color": text,
                "grid.color": grid,
                "boxplot.boxprops.color": text,
                "boxplot.whiskerprops.color": text,
                "boxplot.capprops.color": text,
                "boxplot.flierprops.markeredgecolor": text,
                "boxplot.medianprops.color": accent,
                "boxplot.medianprops.linewidth": 1.8,
            }
        ):
            fig = box_plots(runs, figsize=(11, 5.6), fontsize=9)
            for ax in fig.axes:
                ax.grid(axis="y", alpha=1, linewidth=0.6)
            fig.savefig(output / f"weighted_by_case-{theme}.svg", metadata={"Date": None})
            plt.close(fig)


if __name__ == "__main__":
    main()
