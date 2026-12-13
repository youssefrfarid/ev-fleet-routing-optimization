"""Export the three paper figures from the archived benchmark and study runs.

Run this script in the project's development environment. It checks the results
against the published summaries before replacing any of the figure tables.
"""

import csv
import math
import re
import statistics
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import summarize_benchmark as benchmark
import summarize_studies as studies
from matplotlib.cbook import boxplot_stats
from scipy import stats

DATA = studies.PAPER / "data"


def check(label: str, actual: float, published: float, tolerance: float = 0.05) -> None:
    """Raise an error that identifies both numbers on a publication mismatch."""
    if not math.isclose(actual, published, rel_tol=0, abs_tol=tolerance):
        raise ValueError(f"{label}: runs give {actual}, published value is {published}")


def benchmark_rows() -> tuple[list[tuple], list[tuple]]:
    """Check the benchmark summaries and use Matplotlib's original box statistics."""
    runs = benchmark.load_runs()
    with (benchmark.RESULTS_DIR / "summary.csv").open(encoding="utf-8", newline="") as source:
        published = {(row["case"], row["algorithm"]): row for row in csv.DictReader(source)}
    boxes, fliers = [], []
    for case, title in benchmark.PAPER_CASES.items():
        for position, algo in enumerate(benchmark.ORDER, start=1):
            if algo == "rl" and case.startswith("single_"):
                continue
            label = benchmark.NAMES[algo]
            row = published.pop((case, label))
            records = runs[case][algo]
            if set(records) != set(studies.SEEDS) or len(records) != int(row["seeds"]):
                raise ValueError(f"Unexpected seed set for {case}/{label}: {sorted(records)}")
            for metric in benchmark.METRICS:
                mean = statistics.fmean(r["metrics"][metric] for r in records.values())
                check(f"{case}/{label} {metric} mean", mean, float(row[f"{metric}_mean"]))
            values = studies.weighted(records)
            check(f"{case}/{label} weighted sd", statistics.stdev(values), float(row["weighted_sd"]))
            box = boxplot_stats(values, whis=1.5)[0]
            boxes.append((title, label, position, *(box[k] for k in ("whislo", "q1", "med", "q3", "whishi"))))
            fliers.extend((title, label, position, value) for value in box["fliers"])
    if published:
        raise ValueError(f"Unprocessed published cases/algorithms: {list(published)}")
    return boxes, fliers


def inertia_rows(runs: dict) -> list[tuple]:
    """Check final objectives and compute the median and quartiles at every iteration."""
    columns = []
    finals = {}
    # Published in results/studies/summary.md (Double-Baseline, ten paired seeds).
    for variant, mean, sd in (("static", 2410.5, 677.5), ("adaptive", 2133.5, 573.3)):
        records = runs["inertia", variant]
        values = finals[variant] = studies.weighted(records)
        history = np.array([records[s]["best_history"] for s in studies.SEEDS])
        if history.shape != (10, 150) or not np.array_equal(history[:, -1], values):
            raise ValueError(f"{variant}: expected 150 iterations ending at each seed's reported objective")
        check(f"{variant} mean", statistics.fmean(values), mean)
        check(f"{variant} sd", statistics.stdev(values), sd)
        columns.extend(np.percentile(history, [50, 25, 75], axis=0))
    pairs = zip(finals["adaptive"], finals["static"], strict=True)
    check("adaptive wins", sum(a < s for a, s in pairs), 5)
    check("inertia Wilcoxon p", stats.wilcoxon(finals["static"], finals["adaptive"]).pvalue, 0.301, 0.0005)
    return list(zip(range(150), *columns, strict=True))


def grid_rows(runs: dict) -> list[tuple]:
    """Check each grid mean and sample deviation, pooled swarm means and rank test."""
    report = (studies.STUDIES / "summary.md").read_text(encoding="utf-8")
    grid_section = report.split("## PSO grid search", 1)[1].split("## Parameter sensitivity", 1)[0]
    rows = []
    pooled = defaultdict(list)
    for swarm, w, c, mean, sd in re.findall(
        r"^\| (\d+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) ± ([\d.]+) \|$", grid_section, re.MULTILINE
    ):
        variant = f"swarm{swarm}_w{w}_c{c}"
        records = runs["pso_grid", variant]
        setting = (int(swarm), float(w), float(c), float(c))
        if set(records) != set(range(5)) or any(
            tuple(r["kwargs"][k] for k in ("swarm_size", "w", "c1", "c2")) != setting for r in records.values()
        ):
            raise ValueError(f"Grid runs do not match the five published seeds/settings for {variant}")
        values = studies.weighted(records, range(5))
        actual = statistics.fmean(values)
        check(f"{variant} mean", actual, float(mean))
        check(f"{variant} sd", statistics.stdev(values), float(sd))
        rows.append((*setting[:3], actual))
        pooled[int(swarm)].extend(values)
    if len(rows) != 18 or len({row[:3] for row in rows}) != 18:
        raise ValueError("Expected 18 distinct published grid settings")
    for swarm, mean in ((30, 2419.6), (45, 2010.1), (60, 2009.1)):
        check(f"swarm {swarm} mean", statistics.fmean(pooled[swarm]), mean)
    check("grid Kruskal-Wallis p", stats.kruskal(*pooled.values()).pvalue, 0.00176, 0.000005)
    if min(rows, key=lambda row: row[3])[:3] != (60, 0.8, 1.7):
        raise ValueError("Best grid setting differs from the published (60, 0.8, 1.7)")
    # pgfplots reads one matrix per c, with the horizontal coordinate varying first.
    return sorted(rows, key=lambda row: (row[2], row[1], row[0]))


def write_table(path: Path, header: str, rows: Iterable[tuple]) -> None:
    """Write a numeric plot table with stable line endings."""
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(header.split(","))
        writer.writerows(rows)


def main() -> None:
    """Validate the three figures before writing their CSV inputs."""
    runs = studies.load()
    boxes, fliers = benchmark_rows()
    inertia = inertia_rows(runs)
    grid = grid_rows(runs)
    DATA.mkdir(exist_ok=True)
    write_table(
        DATA / "inertia.csv",
        "iteration,static_median,static_q1,static_q3,adaptive_median,adaptive_q1,adaptive_q3",
        inertia,
    )
    write_table(
        DATA / "weighted_by_case.csv", "case,algorithm,position,lower_whisker,q1,median,q3,upper_whisker", boxes
    )
    write_table(DATA / "weighted_fliers.csv", "case,algorithm,position,weighted", fliers)
    for coefficient in sorted({row[2] for row in grid}):
        cells = [row for row in grid if row[2] == coefficient]
        write_table(DATA / f"pso_grid_{coefficient}.csv", "swarm,w,c,mean", cells)


if __name__ == "__main__":
    main()
