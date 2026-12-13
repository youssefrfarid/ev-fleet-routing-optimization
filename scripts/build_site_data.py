"""Build the static data bundle used by the project website.

The bundle keeps benchmark summary rows and four recorded replay timelines
close to the source files while allowing the site to run without a server.
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY_PATH = ROOT / "results" / "summary.csv"
RUNS_PATH = ROOT / "results" / "runs"
OUTPUT_PATH = ROOT / "site" / "assets" / "data.js"

SCENARIO_ORDER = [
    "single_small",
    "single_large",
    "double_baseline",
    "double_sparse",
    "double_balanced",
    "double_premium",
    "double_congested",
    "double_high_demand",
]
ALGORITHM_ORDER = ["SA", "GA", "PSO", "TLBO", "DQN"]
REPLAY_CASES = ("double_baseline", "double_sparse")
REPLAY_ALGORITHMS = ("GA", "PSO")


def parse_summary(path: Path) -> list[dict[str, object]]:
    """Read and type the benchmark rows from ``summary.csv``.

    Args:
        path: Path to the generated benchmark summary.

    Returns:
        Typed rows in the order used by the website.

    Raises:
        ValueError: If the summary does not contain the expected scenarios or
            algorithms.
    """
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    typed_rows: list[dict[str, object]] = []
    for row in rows:
        typed: dict[str, object] = {}
        for key, raw_value in row.items():
            if raw_value is None or raw_value == "":
                typed[key] = None
            elif key in {"case", "algorithm"}:
                typed[key] = raw_value
            elif key == "seeds":
                typed[key] = int(raw_value)
            elif key == "is_best":
                typed[key] = raw_value.lower() == "true"
            else:
                typed[key] = float(raw_value)
        typed_rows.append(typed)

    by_key = {(row["case"], row["algorithm"]): row for row in typed_rows}
    ordered_rows: list[dict[str, object]] = []
    for case in SCENARIO_ORDER:
        required_algorithms = ALGORITHM_ORDER
        if case.startswith("single_"):
            required_algorithms = [algorithm for algorithm in ALGORITHM_ORDER if algorithm != "DQN"]
        for algorithm in required_algorithms:
            row = by_key.get((case, algorithm))
            if row is None:
                raise ValueError(f"Missing summary row for {case}/{algorithm}")
            weighted_seeds: list[float] = []
            run_algorithm = "rl" if algorithm == "DQN" else algorithm.lower()
            for run_path in RUNS_PATH.glob(f"{case}__{run_algorithm}__seed*.json"):
                with run_path.open(encoding="utf-8") as handle:
                    weighted_seeds.append(float(json.load(handle)["metrics"]["weighted"]))
            if len(weighted_seeds) != row["seeds"]:
                raise ValueError(f"Unexpected run count for {case}/{algorithm}")
            row["weighted_seeds"] = sorted(weighted_seeds)
            ordered_rows.append(row)

    if set(by_key) != {(row["case"], row["algorithm"]) for row in ordered_rows}:
        raise ValueError("summary.csv contains an unexpected scenario or algorithm")

    return ordered_rows


def choose_replay(
    summary_rows: list[dict[str, object]],
) -> dict[str, dict[str, dict[str, object]]]:
    """Choose the recorded run closest to each requested summary median.

    Args:
        summary_rows: Typed rows from ``summary.csv``.

    Returns:
        Replay records keyed by scenario and uppercase algorithm name.
    """
    summary_by_key = {(row["case"], row["algorithm"]): row for row in summary_rows}
    replay: dict[str, dict[str, dict[str, object]]] = {}

    for case in REPLAY_CASES:
        replay[case] = {}
        for algorithm in REPLAY_ALGORITHMS:
            summary_row = summary_by_key[(case, algorithm)]
            median = float(summary_row["weighted_median"])
            paths = sorted(RUNS_PATH.glob(f"{case}__{algorithm.lower()}__seed*.json"))
            if len(paths) != int(summary_row["seeds"]):
                raise ValueError(f"Unexpected run count for {case}/{algorithm}")

            candidates: list[tuple[float, int, Path, dict[str, object]]] = []
            for path in paths:
                with path.open(encoding="utf-8") as handle:
                    payload = json.load(handle)
                metrics = payload.get("metrics")
                if not isinstance(metrics, dict):
                    raise TypeError(f"Missing metrics in {path}")
                seed = int(payload["seed"])
                weighted = float(metrics["weighted"])
                candidates.append((abs(weighted - median), seed, path, payload))

            distance, seed, path, payload = min(candidates, key=lambda item: (item[0], item[1]))
            replay[case][algorithm] = {
                "case": payload["case"],
                "algorithm": algorithm,
                "seed": seed,
                "source_file": path.relative_to(ROOT).as_posix(),
                "selection": {
                    "median_weighted": median,
                    "chosen_distance": distance,
                    "rule": "closest weighted value to the summary median; lowest seed breaks ties",
                },
                "metrics": payload["metrics"],
                "timeline": payload["timeline"],
            }

    return replay


def build_bundle() -> dict[str, object]:
    """Build the serializable site data object."""
    summary = parse_summary(SUMMARY_PATH)
    return {
        "scenario_order": SCENARIO_ORDER,
        "algorithm_order": ALGORITHM_ORDER,
        "summary": summary,
        "replay": choose_replay(summary),
    }


def main() -> None:
    """Write ``site/assets/data.js`` from the committed benchmark outputs."""
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    bundle = json.dumps(build_bundle(), ensure_ascii=False, indent=2, allow_nan=False)
    OUTPUT_PATH.write_text(f"window.DATA = {bundle};\n", encoding="utf-8")


if __name__ == "__main__":
    main()
