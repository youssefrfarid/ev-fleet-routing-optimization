"""Summarize the secondary studies: PSO inertia, PSO grid search, and parameter sensitivity.

Reads ``results/studies/*/*.json`` from ``scripts/run_studies.py`` and, for each algorithm's default
configuration, the matching main-benchmark runs on ``double_balanced``. Writes ``results/studies/summary.md``,
PNG figures under ``results/figures/``, and the paper's sensitivity table and figures under ``paper/``.
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "results" / "studies"
RUNS = ROOT / "results" / "runs"
PAPER = ROOT / "paper"
SEEDS = range(10)
# Sensitivity rows: (algorithm label, configuration label, study variant or None for the benchmark default).
SENSITIVITY_ROWS = [
    ("SA", "Conservative ($T_0$ 30, 1000 it.)", "sa_conservative"),
    ("SA", "Default ($T_0$ 60, 1500 it.)", None),
    ("SA", "Aggressive ($T_0$ 100, 2000 it.)", "sa_aggressive"),
    ("GA", "Small pop.\\ (30, 150 gen.)", "ga_small_pop"),
    ("GA", "Default (50, 120 gen.)", None),
    ("GA", "Large pop.\\ (80, 100 gen.)", "ga_large_pop"),
    ("PSO", "Exploration ($w$ 0.8, $c$ 1.5)", "pso_exploration"),
    ("PSO", "Default ($w$ 0.5, $c$ 1.7)", None),
    ("PSO", "Exploitation ($w$ 0.3, $c_1$ 2.0, $c_2$ 2.5)", "pso_exploitation"),
    ("TLBO", "Small (30, 80 it.)", "tlbo_small"),
    ("TLBO", "Default (50, 100 it.)", None),
    ("TLBO", "Large (70, 120 it.)", "tlbo_large"),
    ("DQN", "Short (200 episodes)", "rl_quick"),
    ("DQN", "Default (500 episodes)", None),
    ("DQN", "Wide (256 units, lr $5\\cdot10^{-4}$)", "rl_deep"),
]
BENCH_ALGO = {"SA": "sa", "GA": "ga", "PSO": "pso", "TLBO": "tlbo", "DQN": "rl"}


def load() -> dict[tuple[str, str], dict[int, dict]]:
    """Return runs[(study, variant)][seed] = record, failing on any infeasible run."""
    runs: dict[tuple[str, str], dict[int, dict]] = defaultdict(dict)
    for path in sorted(STUDIES.glob("*/*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if not record["feasible"]:
            raise ValueError(f"{path} holds an infeasible plan.")
        runs[(record["study"], record["variant"])][record["seed"]] = record
    return runs


def weighted(records: dict[int, dict], seeds=SEEDS) -> list[float]:
    """Weighted objective per seed, in seed order."""
    return [records[s]["metrics"]["weighted"] for s in seeds]


def bench(algo: str, case: str = "double_balanced") -> dict[int, dict]:
    """Main-benchmark runs of one algorithm on one case."""
    return {s: json.loads((RUNS / f"{case}__{algo}__seed{s:02d}.json").read_text(encoding="utf-8")) for s in SEEDS}


def mean_sd(values: list[float]) -> str:
    """Format mean and standard deviation."""
    return f"{statistics.fmean(values):.1f} ± {statistics.stdev(values):.1f}"


def inertia(runs, report: list[str]) -> None:
    """Static versus adaptive inertia: summary lines and the convergence figure."""
    static, adaptive = weighted(runs[("inertia", "static")]), weighted(runs[("inertia", "adaptive")])
    p = stats.wilcoxon(static, adaptive).pvalue
    wins = sum(a < s for a, s in zip(adaptive, static, strict=True))
    report += [
        "## PSO inertia (double_baseline, 10 seeds)",
        "",
        (
            f"Static w = 0.5: {mean_sd(static)}. Adaptive: {mean_sd(adaptive)}. "
            f"Wilcoxon p = {p:.3g}; adaptive is lower in {wins} of 10 seeds."
        ),
        "",
    ]
    outputs = (
        ("png", (6, 3.4), ROOT / "results" / "figures" / "inertia.png"),
        ("pdf", (3.45, 2.3), PAPER / "figures" / "inertia.pdf"),
    )
    for kind, size, path in outputs:
        fs = 7 if kind == "pdf" else 10
        fig, ax = plt.subplots(figsize=size)
        for variant, color in (("static", "#7a8794"), ("adaptive", "#1c5fd0")):
            curves = np.array([runs[("inertia", variant)][s]["best_history"] for s in SEEDS])
            x = np.arange(curves.shape[1])
            ax.plot(x, np.median(curves, axis=0), color=color, label=f"{variant.capitalize()} inertia (median)")
            low, high = np.percentile(curves, 25, axis=0), np.percentile(curves, 75, axis=0)
            ax.fill_between(x, low, high, color=color, alpha=0.2, linewidth=0)
        ax.set_xlabel("Iteration", fontsize=fs)
        ax.set_ylabel("Best weighted objective", fontsize=fs)
        ax.tick_params(labelsize=fs)
        ax.legend(fontsize=fs - 0.5, frameon=False)
        ax.grid(alpha=0.3)
        fig.tight_layout(pad=0.3)
        fig.savefig(path, dpi=180)
        plt.close(fig)


def grid(runs, report: list[str]) -> None:
    """PSO grid search: per-configuration means, swarm-size effect, and the heatmap."""
    seeds = range(5)
    rows = []
    for (study, _variant), recs in runs.items():
        if study != "pso_grid":
            continue
        kw = next(iter(recs.values()))["kwargs"]
        values = weighted(recs, seeds)
        rows.append((kw["swarm_size"], kw["w"], kw["c1"], statistics.fmean(values), statistics.stdev(values), values))
    rows.sort()
    by_swarm = defaultdict(list)
    for swarm, _, _, _, _, values in rows:
        by_swarm[swarm] += values
    kruskal = stats.kruskal(*by_swarm.values())
    best = min(rows, key=lambda r: r[3])
    report += [
        "## PSO grid search (double_baseline, 5 seeds per configuration)",
        "",
        "| Swarm | w | c1 = c2 | Mean ± sd |",
        "|---|---|---|---|",
        *[f"| {s} | {w} | {c} | {m:.1f} ± {sd:.1f} |" for s, w, c, m, sd, _ in rows],
        "",
        "Mean by swarm size: "
        + ", ".join(f"{s}: {statistics.fmean(v):.1f}" for s, v in sorted(by_swarm.items()))
        + f". Kruskal-Wallis across swarm sizes: p = {kruskal.pvalue:.3g}. "
        f"Best mean: swarm {best[0]}, w {best[1]}, c {best[2]} ({best[3]:.1f} ± {best[4]:.1f}).",
        "",
    ]
    swarms, ws, cs = sorted({r[0] for r in rows}), sorted({r[1] for r in rows}), sorted({r[2] for r in rows})
    vmin, vmax = min(r[3] for r in rows), max(r[3] for r in rows)
    outputs = (
        ("png", (8, 3.2), ROOT / "results" / "figures" / "pso_grid.png"),
        ("pdf", (3.45, 1.9), PAPER / "figures" / "pso_grid.pdf"),
    )
    for kind, size, path in outputs:
        fs = 6.5 if kind == "pdf" else 10
        fig, axes = plt.subplots(1, len(cs), figsize=size, sharey=True)
        for ax, c in zip(axes, cs, strict=True):
            m = np.array([[next(r[3] for r in rows if (r[0], r[1], r[2]) == (s, w, c)) for s in swarms] for w in ws])
            im = ax.imshow(m, cmap="viridis_r", vmin=vmin, vmax=vmax, origin="lower")
            for i in range(len(ws)):
                for j in range(len(swarms)):
                    shade = "white" if m[i, j] > (vmin + vmax) / 2 else "black"
                    ax.text(j, i, f"{m[i, j]:.0f}", ha="center", va="center", fontsize=fs - 0.5, color=shade)
            ax.set_xticks(range(len(swarms)), swarms, fontsize=fs)
            ax.set_yticks(range(len(ws)), ws, fontsize=fs)
            ax.set_xlabel("Swarm size", fontsize=fs)
            ax.set_title(f"$c_1 = c_2 = {c}$", fontsize=fs + 0.5)
        axes[0].set_ylabel("Starting inertia $w$", fontsize=fs)
        fig.colorbar(im, ax=list(axes), shrink=0.85).ax.tick_params(labelsize=fs)
        fig.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(fig)


def sensitivity(runs, report: list[str]) -> None:
    """Parameter sensitivity on double_balanced: Markdown rows and the paper table."""
    report += [
        "## Parameter sensitivity (double_balanced, 10 seeds)",
        "",
        "| Algorithm | Configuration | Mean ± sd | Cost (EGP) | vs default (Wilcoxon p) |",
        "|---|---|---|---|---|",
    ]
    tex = [
        r"\begin{table}[H]",
        r"\centering",
        (
            r"\caption{Parameter Sensitivity on Double-Balanced (10 seeds; $f$ mean $\pm$ sd)."
            r" $^{*}$: differs from the default (Wilcoxon signed-rank, $p < 0.05$).}"
        ),
        r"\label{tab:sensitivity}",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular}{llc}",
        r"\toprule",
        r"\textbf{Alg.} & \textbf{Configuration} & \textbf{$f$} \\",
    ]
    previous = None
    for algo, label, variant in SENSITIVITY_ROWS:
        default = bench(BENCH_ALGO[algo])
        records = default if variant is None else runs[("sensitivity", variant)]
        values = weighted(records)
        cost = statistics.fmean(r["metrics"]["cost"] for r in records.values())
        p = None if variant is None else stats.wilcoxon(values, weighted(default)).pvalue
        plain = label.replace("$", "").replace("\\cdot10^{-4}", "e-4").replace(".\\ ", ". ")
        report.append(
            f"| {algo} | {plain} | {mean_sd(values)} | {cost:.1f} | {'default' if p is None else f'{p:.3g}'} |"
        )
        if algo != previous:
            tex.append(r"\midrule")
            previous = algo
        mark = "$^{*}$" if p is not None and p < 0.05 else ""
        tex.append(
            f"{algo} & {label} & {statistics.fmean(values):.1f} $\\pm$ {statistics.stdev(values):.1f}{mark} \\\\"
        )
    tex += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    report.append("")
    header = "% Generated by scripts/summarize_studies.py from results/. Do not edit by hand.\n"
    (PAPER / "generated" / "sensitivity_table.tex").write_text(header + "\n".join(tex), encoding="utf-8")


def main() -> None:
    """Write the study summary, figures, and paper table."""
    runs = load()
    for folder in (ROOT / "results" / "figures", PAPER / "figures", PAPER / "generated"):
        folder.mkdir(exist_ok=True)
    report = ["# Secondary studies", ""]
    inertia(runs, report)
    grid(runs, report)
    sensitivity(runs, report)
    (STUDIES / "summary.md").write_text("\n".join(report), encoding="utf-8")
    print(f"Wrote {STUDIES / 'summary.md'} and the figures.")


if __name__ == "__main__":
    main()
