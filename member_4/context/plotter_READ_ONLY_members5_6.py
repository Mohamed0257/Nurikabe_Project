from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MaxNLocator

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

SOLVER_LABELS: dict[str, str] = {
    "backtracking": "Backtracking",
    "genetic": "GA",
    "memetic": "MA",
}
SOLVER_COLORS: dict[str, str] = {
    "backtracking": "#4c78a8",
    "genetic": "#f58518",
    "memetic": "#54a24b",
}
MAX_CONVERGENCE_PLOTS: int = 6
ABLATION_FACTORS: list[tuple[str, str]] = [
    ("parent_selection", "Parent Selection"),
    ("crossover", "Crossover"),
    ("mutation", "Mutation"),
    ("population_size", "Population Size"),
    ("local_search", "Local Search (GA vs. MA)"),
    ("survivor_elitism", "Survivor Selection / Elitism"),
]
ABLATION_COLORS: list[str] = ["#4c78a8", "#e45756", "#72b7b2", "#b279a2"]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot benchmark charts from the files produced by src/experiments/runner.py."
    )
    parser.add_argument("--results-dir", type=str, default=str(PROJECT_ROOT / "results"))
    return parser.parse_args(argv)


def read_summary(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_history(json_path: Path) -> list[dict[str, object]]:
    with json_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"{json_path} must contain a JSON list.")
    return data


def puzzle_label(puzzle_id: str, rows: str | int, cols: str | int) -> str:
    return f"{puzzle_id}\n({rows}x{cols})"


def collect_puzzles(rows: list[dict[str, str]]) -> list[tuple[str, str, str, str]]:
    seen: dict[tuple[str, str], tuple[str, str, str, str]] = {}
    for row in rows:
        key = (row["dataset_file"], row["puzzle_id"])
        if key not in seen:
            seen[key] = (row["dataset_file"], row["puzzle_id"], row["rows"], row["cols"])
    return list(seen.values())


def lookup(rows: list[dict[str, str]], dataset_file: str, puzzle_id: str, solver: str, column: str) -> float:
    for row in rows:
        if (
            row["dataset_file"] == dataset_file
            and row["puzzle_id"] == puzzle_id
            and row["solver"] == solver
        ):
            try:
                return float(row[column])
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def annotate_bars(ax: plt.Axes, bars: list, fmt: str, vertical: bool) -> None:
    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            format(height, fmt),
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            rotation=90 if vertical else 0,
            fontsize=7,
        )


def grouped_bars(
    ax: plt.Axes,
    labels: list[str],
    series: dict[str, list[float]],
    value_format: str,
) -> None:
    count = len(series)
    width = 0.8 / count
    positions = np.arange(len(labels))
    for index, (solver, values) in enumerate(series.items()):
        offset = (index - (count - 1) / 2) * width
        bars = ax.bar(
            positions + offset,
            values,
            width,
            label=SOLVER_LABELS[solver],
            color=SOLVER_COLORS[solver],
            edgecolor="white",
            linewidth=0.5,
            zorder=3,
        )
        annotate_bars(ax, list(bars), value_format, len(labels) > 4)
    ax.set_xticks(positions)
    rotation = 30 if len(labels) > 4 else 0
    ax.set_xticklabels(labels, rotation=rotation, ha="right" if rotation else "center", fontsize=8)
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.legend(loc="upper left", ncol=count)


def plot_execution_time_chart(rows: list[dict[str, str]], output_path: Path) -> None:
    puzzles = collect_puzzles(rows)
    labels = [puzzle_label(pid, r, c) for _, pid, r, c in puzzles]

    time_series = {
        solver: [lookup(rows, ds, pid, solver, "elapsed_time") for ds, pid, _, _ in puzzles]
        for solver in ("backtracking", "genetic", "memetic")
    }
    penalty_series = {
        solver: [lookup(rows, ds, pid, solver, "best_penalty") for ds, pid, _, _ in puzzles]
        for solver in ("genetic", "memetic")
    }

    fig, (ax_time, ax_penalty) = plt.subplots(1, 2, figsize=(13, 5.5), dpi=200)

    grouped_bars(ax_time, labels, time_series, ".3f")
    ax_time.set_ylabel("Execution time (seconds)")
    ax_time.set_xlabel("Puzzle")
    ax_time.set_title("Execution Time")
    positive = [v for values in time_series.values() for v in values if v > 0]
    if positive and max(positive) / min(positive) > 100:
        ax_time.set_yscale("log")
        ax_time.set_ylabel("Execution time (seconds, log scale)")
        ax_time.set_ylim(top=max(positive) * 8)
    else:
        ax_time.set_ylim(0, max(positive, default=1.0) * 1.3)

    grouped_bars(ax_penalty, labels, penalty_series, ".1f")
    ax_penalty.set_ylabel("Final best penalty (lower is better, 0 = solved)")
    ax_penalty.set_xlabel("Puzzle")
    ax_penalty.set_title("Final Best Penalty")
    top = max((v for values in penalty_series.values() for v in values), default=0.0)
    ax_penalty.set_ylim(0, top * 1.3 if top > 0 else 1.0)

    fig.suptitle("Nurikabe Solvers Comparison: Execution Time & Final Penalty", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output_path)
    plt.close(fig)


def to_int(value: object) -> int:
    return int(str(value))


def to_floats(value: object) -> list[float]:
    if not isinstance(value, list):
        return []
    return [float(item) for item in value]


def select_representatives(history: list[dict[str, object]]) -> list[dict[str, object]]:
    if len(history) <= MAX_CONVERGENCE_PLOTS:
        return history

    groups: dict[tuple[int, int], list[dict[str, object]]] = {}
    for entry in history:
        size = (to_int(entry["rows"]), to_int(entry["cols"]))
        groups.setdefault(size, []).append(entry)

    ordered_sizes = sorted(groups, key=lambda s: (s[0] * s[1], s))
    selected: list[dict[str, object]] = []
    depth = 0
    while len(selected) < MAX_CONVERGENCE_PLOTS:
        added = False
        for size in ordered_sizes:
            if depth < len(groups[size]) and len(selected) < MAX_CONVERGENCE_PLOTS:
                selected.append(groups[size][depth])
                added = True
        if not added:
            break
        depth += 1

    selected.sort(key=lambda e: (to_int(e["rows"]) * to_int(e["cols"]), str(e["puzzle_id"])))
    return selected


def plot_history(ax: plt.Axes, values: list[float], label: str, color: str, style: str) -> None:
    if not values:
        return
    x = list(range(len(values)))
    marker = "o" if len(values) == 1 else None
    ax.plot(x, values, label=label, color=color, linestyle=style, linewidth=1.8, marker=marker, markersize=6)


def plot_convergence(history: list[dict[str, object]], output_path: Path) -> None:
    selected = select_representatives(history)
    count = max(1, len(selected))
    columns = 2
    grid_rows = (count + columns - 1) // columns

    fig, axes = plt.subplots(grid_rows, columns, figsize=(13, 4.2 * grid_rows), dpi=200, squeeze=False)
    flat = list(axes.flatten())

    for ax, entry in zip(flat, selected):
        ga = to_floats(entry["ga_penalty_history"])
        ma = to_floats(entry["ma_penalty_history"])
        plot_history(ax, ga, "Genetic Algorithm (GA)", SOLVER_COLORS["genetic"], "--")
        plot_history(ax, ma, "Memetic Algorithm (MA)", SOLVER_COLORS["memetic"], "-")
        ax.set_title(f"{entry['puzzle_id']} ({entry['rows']}x{entry['cols']})")
        ax.set_xlabel("Generation")
        ax.set_ylabel("Best penalty")
        ax.grid(alpha=0.3)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.legend()

    for ax in flat[len(selected):]:
        ax.set_visible(False)

    fig.suptitle("GA vs. MA Convergence Curve (Best Penalty over Generations)", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(output_path)
    plt.close(fig)


def plot_single_convergence(
    history: list[dict[str, object]],
    output_path: Path,
    key: str,
    label: str,
    color: str,
    title: str,
) -> None:
    selected = select_representatives(history)
    count = max(1, len(selected))
    columns = 2
    grid_rows = (count + columns - 1) // columns

    fig, axes = plt.subplots(grid_rows, columns, figsize=(13, 4.2 * grid_rows), dpi=200, squeeze=False)
    flat = list(axes.flatten())

    for ax, entry in zip(flat, selected):
        plot_history(ax, to_floats(entry[key]), label, color, "-")
        ax.set_title(f"{entry['puzzle_id']} ({entry['rows']}x{entry['cols']})")
        ax.set_xlabel("Generation")
        ax.set_ylabel("Best penalty")
        ax.grid(alpha=0.3)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.legend()

    for ax in flat[len(selected):]:
        ax.set_visible(False)

    fig.suptitle(title, fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(output_path)
    plt.close(fig)


def plot_ga_convergence(history: list[dict[str, object]], output_path: Path) -> None:
    plot_single_convergence(
        history,
        output_path,
        "ga_penalty_history",
        "Genetic Algorithm (GA)",
        SOLVER_COLORS["genetic"],
        "Genetic Algorithm (GA) Convergence Curve across Generations",
    )


def plot_ma_convergence(history: list[dict[str, object]], output_path: Path) -> None:
    plot_single_convergence(
        history,
        output_path,
        "ma_penalty_history",
        "Memetic Algorithm (MA)",
        SOLVER_COLORS["memetic"],
        "Memetic Algorithm (MA) Convergence Curve across Generations",
    )


def read_ablation(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def ablation_penalty(
    rows: list[dict[str, str]], factor: str, setting: str, puzzle_key: tuple[str, str, str]
) -> float:
    value = 0.0
    for row in rows:
        if (
            row["factor"] == factor
            and row["setting"] == setting
            and (row["puzzle_id"], row["rows"], row["cols"]) == puzzle_key
        ):
            try:
                value = float(row["best_penalty"])
            except (TypeError, ValueError):
                value = 0.0
    return value


def plot_ablation_chart(rows: list[dict[str, str]], output_path: Path) -> None:
    fig, axes = plt.subplots(3, 2, figsize=(15, 11.5), dpi=200)
    flat = list(axes.flatten())

    for ax, (factor, title) in zip(flat, ABLATION_FACTORS):
        factor_rows = [row for row in rows if row["factor"] == factor]
        settings = list(dict.fromkeys(row["setting"] for row in factor_rows))
        puzzles = list(
            dict.fromkeys((row["puzzle_id"], row["rows"], row["cols"]) for row in factor_rows)
        )
        ax.set_title(title)
        ax.set_ylabel("Final best penalty (lower is better)")
        ax.set_xlabel("Setting")
        if not settings or not puzzles:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
            continue

        count = len(puzzles)
        width = 0.8 / count
        positions = np.arange(len(settings))
        top = 0.0
        for index, puzzle_key in enumerate(puzzles):
            values = [ablation_penalty(rows, factor, setting, puzzle_key) for setting in settings]
            top = max(top, max(values))
            offset = (index - (count - 1) / 2) * width
            bars = ax.bar(
                positions + offset,
                values,
                width,
                label=f"{puzzle_key[0]} ({puzzle_key[1]}x{puzzle_key[2]})",
                color=ABLATION_COLORS[index % len(ABLATION_COLORS)],
                edgecolor="white",
                linewidth=0.5,
                zorder=3,
            )
            annotate_bars(ax, list(bars), ".1f", len(settings) > 3)
        ax.set_xticks(positions)
        ax.set_xticklabels(settings, rotation=20, ha="right", fontsize=8)
        ax.set_ylim(0, top * 1.3 if top > 0 else 1.0)
        ax.grid(axis="y", alpha=0.3, zorder=0)
        ax.legend(loc="upper left", fontsize=8)

    fig.suptitle("GA / MA Parameter and Operator Sensitivity Analysis", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(output_path)
    plt.close(fig)


def main() -> None:
    args = parse_args()
    results_dir = Path(args.results_dir)
    csv_path = results_dir / "benchmark_summary.csv"
    json_path = results_dir / "convergence_history.json"

    missing = [path for path in (csv_path, json_path) if not path.is_file()]
    if missing:
        names = ", ".join(str(path) for path in missing)
        print(
            f"Missing input file(s): {names}\n"
            "Run src/experiments/runner.py first to generate the benchmark results.",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        rows = read_summary(csv_path)
        history = read_history(json_path)
    except (OSError, ValueError, KeyError) as exc:
        print(f"Error reading results: {exc}", file=sys.stderr)
        sys.exit(1)

    if not rows or not history:
        print("Results files are empty. Run src/experiments/runner.py again.", file=sys.stderr)
        sys.exit(1)

    time_chart = results_dir / "execution_time_chart.png"
    convergence_chart = results_dir / "convergence_plot.png"

    ga_chart = results_dir / "ga_convergence_plot.png"
    ma_chart = results_dir / "ma_convergence_plot.png"
    ablation_csv = results_dir / "ablation_study.csv"
    ablation_chart = results_dir / "ablation_study_chart.png"

    plot_execution_time_chart(rows, time_chart)
    plot_convergence(history, convergence_chart)
    plot_ga_convergence(history, ga_chart)
    plot_ma_convergence(history, ma_chart)

    print(f"Saved: {time_chart}")
    print(f"Saved: {convergence_chart}")
    print(f"Saved: {ga_chart}")
    print(f"Saved: {ma_chart}")

    if ablation_csv.is_file():
        try:
            ablation_rows = read_ablation(ablation_csv)
        except (OSError, ValueError, KeyError) as exc:
            print(f"Error reading ablation results: {exc}", file=sys.stderr)
            sys.exit(1)
        if ablation_rows:
            plot_ablation_chart(ablation_rows, ablation_chart)
            print(f"Saved: {ablation_chart}")


if __name__ == "__main__":
    main()
