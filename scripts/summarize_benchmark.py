"""Summarize the multi-seed benchmark into tables, significance tests, and a figure.

Reads every ``results/runs/*.json`` written by ``scripts/run_benchmark.py``. Writes ``results/summary.csv``
(one row per case and algorithm), ``results/summary.md`` (tables plus a Friedman test per case and Holm-corrected
Wilcoxon tests against the best algorithm), and ``results/figures/weighted_by_case.png``.
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

from ev_fleet_routing.common.case_studies import list_case_studies

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
ORDER = ["sa", "ga", "pso", "tlbo", "rl"]
NAMES = {"sa": "SA", "ga": "GA", "pso": "PSO", "tlbo": "TLBO", "rl": "DQN"}
METRICS = ["weighted", "makespan", "cost", "queue_time", "energy_kwh", "runtime"]
ALPHA = 0.05


def load_runs() -> dict[str, dict[str, dict[int, dict]]]:
    """Return runs[case][algorithm][seed] = record, failing on any infeasible run."""
    runs: dict[str, dict[str, dict[int, dict]]] = defaultdict(lambda: defaultdict(dict))
    files = sorted((RESULTS_DIR / "runs").glob("*.json"))
    if not files:
        raise SystemExit("No runs found in results/runs/. Run scripts/run_benchmark.py first.")
    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        if not record["feasible"]:
            raise ValueError(f"{path.name} holds an infeasible plan; every published run must be feasible.")
        runs[record["case"]][record["algorithm"]][record["seed"]] = record
    return runs


def holm(pvalues: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni adjusted p-values."""
    ordered = sorted(pvalues.items(), key=lambda kv: kv[1])
    adjusted, running = {}, 0.0
    for rank, (key, p) in enumerate(ordered):
        running = max(running, min(1.0, (len(ordered) - rank) * p))
        adjusted[key] = running
    return adjusted


def case_tests(by_algo: dict[str, dict[int, dict]]) -> tuple[str, str, dict[str, float]]:
    """Friedman test over seeds shared by all algorithms, then Wilcoxon of each algorithm against the best mean."""
    algos = [a for a in ORDER if a in by_algo]
    seeds = sorted(set.intersection(*(set(by_algo[a]) for a in algos)))
    values = {a: [by_algo[a][s]["metrics"]["weighted"] for s in seeds] for a in algos}
    best = min(algos, key=lambda a: statistics.fmean(values[a]))
    if len(seeds) < 5 or len(algos) < 3:
        return best, "Not enough seeds for significance tests.", {}
    friedman = stats.friedmanchisquare(*(values[a] for a in algos))
    raw = {a: stats.wilcoxon(values[best], values[a]).pvalue for a in algos if a != best}
    summary = f"Friedman chi2 = {friedman.statistic:.2f}, p = {friedman.pvalue:.2g} (n = {len(seeds)} seeds)."
    return best, summary, holm(raw)


def main() -> None:
    """Write the summary CSV, the Markdown report, and the figure."""
    runs = load_runs()
    cases = [c for c in list_case_studies() if c.case_id in runs]
    config = json.loads((RESULTS_DIR / "benchmark_config.json").read_text(encoding="utf-8"))
    rows = []
    report = [
        "# Benchmark summary",
        "",
        (
            f"Commit `{config['commit'][:7]}`, seeds {config['seeds'][0]} to {config['seeds'][-1]}. "
            "Weighted objective = makespan (min) + charging cost (EGP); lower is better. "
            "Tests: Friedman across algorithms, then Wilcoxon signed-rank against the best mean, "
            f"Holm-corrected, alpha = {ALPHA}."
        ),
        "",
    ]

    for case in cases:
        by_algo = runs[case.case_id]
        best, friedman, adjusted = case_tests(by_algo)
        report += [
            f"## {case.name} (`{case.case_id}`)",
            "",
            friedman,
            "",
            (
                "| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) "
                "| Runtime (s) | vs best (Holm p) |"
            ),
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for algo in ORDER:
            if algo not in by_algo:
                continue
            records = list(by_algo[algo].values())
            m = {k: [r["metrics"][k] for r in records] for k in METRICS}
            sd = statistics.stdev(m["weighted"]) if len(records) > 1 else 0.0
            row = {
                "case": case.case_id,
                "algorithm": NAMES[algo],
                "seeds": len(records),
                **{f"{k}_mean": statistics.fmean(v) for k, v in m.items()},
                "weighted_sd": sd,
                "weighted_min": min(m["weighted"]),
                "weighted_median": statistics.median(m["weighted"]),
            }
            rows.append(row)
            p = adjusted.get(algo)
            if algo == best:
                verdict = "best"
            elif p is None:
                verdict = "n/a"
            else:
                verdict = f"{p:.3g} ({'differs' if p < ALPHA else 'no sig. difference'})"
            name = f"{NAMES[algo]} **(best)**" if algo == best else NAMES[algo]
            report.append(
                f"| {name} | {len(records)} | {row['weighted_mean']:.1f} ± {sd:.1f} | {row['weighted_min']:.1f} "
                f"| {row['makespan_mean']:.1f} | {row['cost_mean']:.1f} | {row['queue_time_mean']:.1f} "
                f"| {row['runtime_mean']:.0f} | {verdict} |"
            )
        report.append("")

    with (RESULTS_DIR / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (RESULTS_DIR / "summary.md").write_text("\n".join(report), encoding="utf-8")

    fig_dir = RESULTS_DIR / "figures"
    fig_dir.mkdir(exist_ok=True)
    cols = 4
    nrows = -(-len(cases) // cols)
    fig, axes = plt.subplots(nrows, cols, figsize=(4 * cols, 3.4 * nrows), squeeze=False)
    for ax, case in zip(axes.flat, cases, strict=False):
        algos = [a for a in ORDER if a in runs[case.case_id]]
        data = [[r["metrics"]["weighted"] for r in runs[case.case_id][a].values()] for a in algos]
        ax.boxplot(data, tick_labels=[NAMES[a] for a in algos])
        ax.set_title(case.name, fontsize=10)
        ax.set_ylabel("Weighted objective")
        ax.grid(axis="y", alpha=0.3)
    for ax in list(axes.flat)[len(cases) :]:
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(fig_dir / "weighted_by_case.png", dpi=180)
    print(f"Wrote {RESULTS_DIR / 'summary.md'}, summary.csv, and figures/weighted_by_case.png")


if __name__ == "__main__":
    main()
