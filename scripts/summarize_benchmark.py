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

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
PAPER_DIR = ROOT / "paper"
# Row order and short names for the paper table, matching the case-study table in the paper.
PAPER_CASES = {
    "single_small": "Single-Small",
    "single_large": "Single-Large",
    "double_baseline": "Double-Baseline",
    "double_sparse": "Double-Sparse",
    "double_balanced": "Double-Balanced",
    "double_premium": "Double-Premium",
    "double_congested": "Double-Congested",
    "double_high_demand": "Double-High Demand",
}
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


def box_plots(runs: dict, figsize: tuple[float, float], fontsize: float):
    """One box plot of the weighted objective per case, cases in the paper's order."""
    cases = [c for c in PAPER_CASES if c in runs]
    fig, axes = plt.subplots(2, 4, figsize=figsize, squeeze=False)
    for ax, case_id in zip(axes.flat, cases, strict=False):
        algos = [a for a in ORDER if a in runs[case_id]]
        data = [[r["metrics"]["weighted"] for r in runs[case_id][a].values()] for a in algos]
        ax.boxplot(data, tick_labels=[NAMES[a] for a in algos], widths=0.6, flierprops={"markersize": 3})
        ax.set_title(PAPER_CASES[case_id], fontsize=fontsize + 1)
        ax.tick_params(labelsize=fontsize)
        ax.grid(axis="y", alpha=0.3)
    for ax in axes[:, 0]:
        ax.set_ylabel("Weighted objective $f$", fontsize=fontsize)
    for ax in list(axes.flat)[len(cases) :]:
        ax.axis("off")
    fig.tight_layout(pad=0.4)
    return fig


def write_paper_table(rows: list[dict]) -> None:
    """Write paper/generated/benchmark_table.tex: mean and sd per case and algorithm, best in bold."""
    cell = {(r["case"], r["algorithm"]): r for r in rows}
    algos = [NAMES[a] for a in ORDER]
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        (
            r"\caption{Weighted objective $f$ over 10 seeds (mean $\pm$ standard deviation; lower is better). Bold: best mean."
            r" $^{\dagger}$: not significantly different from the best (Wilcoxon signed-rank, Holm-corrected, $p \geq 0.05$)."
            r" The DQN environment models the double-fork network only.}"
        ),
        r"\label{tab:benchmark}",
        r"\begin{tabular}{l" + "c" * len(algos) + "}",
        r"\toprule",
        r"\textbf{Scenario} & " + " & ".join(rf"\textbf{{{a}}}" for a in algos) + r" \\",
        r"\midrule",
    ]
    for case_id, short in PAPER_CASES.items():
        cells = []
        for a in algos:
            r = cell.get((case_id, a))
            if r is None:
                cells.append("--")
                continue
            text = f"{r['weighted_mean']:.1f} $\\pm$ {r['weighted_sd']:.1f}"
            if r["is_best"]:
                text = rf"\textbf{{{text}}}"
            elif r["p_vs_best"] != "" and r["p_vs_best"] >= ALPHA:
                text += r"$^{\dagger}$"
            cells.append(text)
        lines.append(f"{short} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""]
    out = PAPER_DIR / "generated" / "benchmark_table.tex"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        "% Generated by scripts/summarize_benchmark.py from results/runs/. Do not edit by hand.\n" + "\n".join(lines),
        encoding="utf-8",
    )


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
                "is_best": algo == best,
                "p_vs_best": adjusted.get(algo, ""),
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

    write_paper_table(rows)

    (RESULTS_DIR / "figures").mkdir(exist_ok=True)
    (PAPER_DIR / "figures").mkdir(exist_ok=True)
    box_plots(runs, (16, 6.8), 10).savefig(RESULTS_DIR / "figures" / "weighted_by_case.png", dpi=180)
    # Paper version at the two-column text width (7.16 in) so fonts print at about 7 pt.
    box_plots(runs, (7.16, 3.9), 6.5).savefig(PAPER_DIR / "figures" / "weighted_by_case.pdf")
    print(f"Wrote {RESULTS_DIR / 'summary.md'}, summary.csv, and figures/weighted_by_case.png")


if __name__ == "__main__":
    main()
