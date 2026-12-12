from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.constraints import is_valid_solution
from src.puzzle import NurikabePuzzle, load_puzzles_from_json
from src.solvers.backtracking import BacktrackingResult, BacktrackingSolver
from src.solvers.genetic import EvolutionaryResult, GeneticSolver
from src.solvers.memetic import MemeticSolver

CSV_COLUMNS: list[str] = [
    "dataset_file",
    "puzzle_id",
    "puzzle_name",
    "rows",
    "cols",
    "solver",
    "solved",
    "verified_valid",
    "elapsed_time",
    "nodes_explored",
    "pruned_branches",
    "timed_out",
    "generations_run",
    "best_penalty",
    "best_fitness",
    "stopped_reason",
]

SOLVER_NAMES: tuple[str, ...] = ("backtracking", "genetic", "memetic")

ABLATION_COLUMNS: list[str] = [
    "factor",
    "setting",
    "puzzle_id",
    "rows",
    "cols",
    "solver",
    "solved",
    "elapsed_time",
    "generations_run",
    "best_penalty",
    "best_fitness",
    "stopped_reason",
]

PREFERRED_ABLATION_IDS: tuple[str, ...] = ("medium_7x7_01", "hard_10x10_01")

ABLATION_PLAN: list[tuple[str, list[tuple[str, Any]]]] = [
    (
        "parent_selection",
        [("tournament", "tournament"), ("roulette", "roulette"), ("ranking", "ranking")],
    ),
    (
        "crossover",
        [
            ("1_point", "single_point"),
            ("2_point", "two_point"),
            ("multi_point", "multi_point"),
            ("uniform", "uniform"),
        ],
    ),
    (
        "mutation",
        [
            ("bit_flip_0.01", ("bit_flip", 0.01)),
            ("bit_flip_0.05", ("bit_flip", 0.05)),
            ("bit_flip_0.15", ("bit_flip", 0.15)),
            ("swap_0.05", ("swap", 0.05)),
            ("inversion_0.15", ("inversion", 0.15)),
        ],
    ),
    (
        "population_size",
        [("pop_30", 30), ("pop_80", 80), ("pop_150", 150)],
    ),
    (
        "local_search",
        [("GA (No Local Search)", "ga"), ("MA (Local Search)", "ma")],
    ),
    (
        "survivor_elitism",
        [
            ("replace_pop (0)", ("replace_population", 0)),
            ("elitist (2)", ("elitist", 2)),
            ("elitist (5)", ("elitist", 5)),
            ("replace_worst", ("replace_worst", 0)),
        ],
    ),
]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Backtracking, Genetic and Memetic solvers on every Nurikabe puzzle in a data directory."
    )
    parser.add_argument("--time-limit", type=float, default=15.0)
    parser.add_argument("--population", type=int, default=80)
    parser.add_argument("--generations", type=int, default=300)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--data-dir", type=str, default=str(PROJECT_ROOT / "data"))
    parser.add_argument("--results-dir", type=str, default=str(PROJECT_ROOT / "results"))
    return parser.parse_args(argv)


def discover_puzzles(data_dir: Path) -> list[tuple[str, NurikabePuzzle]]:
    if not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    entries: list[tuple[str, NurikabePuzzle]] = []
    for path in sorted(data_dir.glob("*.json")):
        try:
            puzzles = load_puzzles_from_json(path)
        except (ValueError, OSError) as exc:
            print(f"Skipping {path.name}: {exc}", file=sys.stderr)
            continue
        entries.extend((path.name, puzzle) for puzzle in puzzles)

    if not entries:
        raise ValueError(f"No puzzles found in {data_dir}")

    entries.sort(key=lambda item: (item[1].rows * item[1].cols, item[0], item[1].puzzle_id))
    return entries


def base_row(dataset_file: str, puzzle: NurikabePuzzle, solver: str) -> dict[str, str]:
    row = {column: "" for column in CSV_COLUMNS}
    row["dataset_file"] = dataset_file
    row["puzzle_id"] = puzzle.puzzle_id
    row["puzzle_name"] = puzzle.name
    row["rows"] = str(puzzle.rows)
    row["cols"] = str(puzzle.cols)
    row["solver"] = solver
    return row


def backtracking_row(
    dataset_file: str, puzzle: NurikabePuzzle, result: BacktrackingResult
) -> dict[str, str]:
    row = base_row(dataset_file, puzzle, "backtracking")
    verified = result.board is not None and is_valid_solution(puzzle, result.board)
    row["solved"] = str(result.solved)
    row["verified_valid"] = str(verified)
    row["elapsed_time"] = f"{result.elapsed_time:.6f}"
    row["nodes_explored"] = str(result.nodes_explored)
    row["pruned_branches"] = str(result.pruned_branches)
    row["timed_out"] = str(result.timed_out)
    if result.timed_out:
        row["stopped_reason"] = "timed_out"
    elif result.solved:
        row["stopped_reason"] = "solved"
    else:
        row["stopped_reason"] = "unsolvable"
    return row


def evolutionary_row(
    dataset_file: str, puzzle: NurikabePuzzle, solver: str, result: EvolutionaryResult
) -> dict[str, str]:
    row = base_row(dataset_file, puzzle, solver)
    verified = result.board is not None and is_valid_solution(puzzle, result.board)
    row["solved"] = str(result.solved)
    row["verified_valid"] = str(verified)
    row["elapsed_time"] = f"{result.elapsed_time:.6f}"
    row["timed_out"] = str(result.stopped_reason == "time_limit")
    row["generations_run"] = str(result.generations_run)
    row["best_penalty"] = f"{result.best_penalty:.4f}"
    row["best_fitness"] = f"{result.best_fitness:.6f}"
    row["stopped_reason"] = result.stopped_reason
    return row


def print_progress(index: int, total: int, puzzle: NurikabePuzzle, row: dict[str, str]) -> None:
    if row["solver"] == "backtracking":
        detail = f"nodes={row['nodes_explored']} pruned={row['pruned_branches']}"
    else:
        detail = f"penalty={row['best_penalty']} generations={row['generations_run']}"
    print(
        f"[{index}/{total}] {puzzle.puzzle_id} ({puzzle.rows}x{puzzle.cols}) "
        f"{row['solver']:<12} solved={row['solved']:<5} verified={row['verified_valid']:<5} "
        f"time={float(row['elapsed_time']):.3f}s {detail} [{row['stopped_reason']}]",
        flush=True,
    )


def run_benchmarks(
    entries: list[tuple[str, NurikabePuzzle]], args: argparse.Namespace
) -> tuple[list[dict[str, str]], list[dict[str, object]]]:
    rows: list[dict[str, str]] = []
    history: list[dict[str, object]] = []
    total = len(entries)

    for index, (dataset_file, puzzle) in enumerate(entries, start=1):
        backtracking = BacktrackingSolver(time_limit=args.time_limit).solve(puzzle)
        bt_row = backtracking_row(dataset_file, puzzle, backtracking)
        rows.append(bt_row)
        print_progress(index, total, puzzle, bt_row)

        genetic = GeneticSolver(
            population_size=args.population,
            max_generations=args.generations,
            time_limit=args.time_limit,
            seed=args.seed,
        ).solve(puzzle)
        ga_row = evolutionary_row(dataset_file, puzzle, "genetic", genetic)
        rows.append(ga_row)
        print_progress(index, total, puzzle, ga_row)

        memetic = MemeticSolver(
            population_size=args.population,
            max_generations=args.generations,
            time_limit=args.time_limit,
            seed=args.seed,
        ).solve(puzzle)
        ma_row = evolutionary_row(dataset_file, puzzle, "memetic", memetic)
        rows.append(ma_row)
        print_progress(index, total, puzzle, ma_row)

        history.append(
            {
                "dataset_file": dataset_file,
                "puzzle_id": puzzle.puzzle_id,
                "puzzle_name": puzzle.name,
                "rows": puzzle.rows,
                "cols": puzzle.cols,
                "ga_penalty_history": [float(value) for value in genetic.penalty_history],
                "ma_penalty_history": [float(value) for value in memetic.penalty_history],
            }
        )

    return rows, history


def save_outputs(
    rows: list[dict[str, str]], history: list[dict[str, object]], results_dir: Path
) -> tuple[Path, Path]:
    results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = results_dir / "benchmark_summary.csv"
    json_path = results_dir / "convergence_history.json"

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    with json_path.open("w", encoding="utf-8") as handle:
        json.dump(history, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    return csv_path, json_path


def select_ablation_entries(
    entries: list[tuple[str, NurikabePuzzle]],
) -> list[tuple[str, NurikabePuzzle]]:
    chosen: list[tuple[str, NurikabePuzzle]] = []
    for wanted in PREFERRED_ABLATION_IDS:
        for entry in entries:
            if entry[1].puzzle_id == wanted and entry not in chosen:
                chosen.append(entry)
                break
    if len(chosen) >= 2:
        return chosen[:2]

    fallback = [entries[len(entries) // 2], entries[-1]]
    for entry in fallback:
        if len(chosen) < 2 and entry not in chosen:
            chosen.append(entry)
    chosen.sort(key=lambda item: (item[1].rows * item[1].cols, item[0], item[1].puzzle_id))
    return chosen


def ablation_solver(
    factor: str, value: Any, base: dict[str, Any]
) -> GeneticSolver:
    settings = dict(base)
    solver_class: type[GeneticSolver] = GeneticSolver
    if factor == "parent_selection":
        settings["selection_method"] = value
    elif factor == "crossover":
        settings["crossover_method"] = value
    elif factor == "mutation":
        settings["mutation_method"] = value[0]
        settings["mutation_rate"] = value[1]
    elif factor == "population_size":
        settings["population_size"] = value
    elif factor == "local_search":
        if value == "ma":
            solver_class = MemeticSolver
    elif factor == "survivor_elitism":
        settings["survivor_method"] = value[0]
        settings["elitism_count"] = value[1]
    else:
        raise ValueError(f"Unknown ablation factor: {factor}")
    return solver_class(**settings)


def ablation_row(
    factor: str,
    setting: str,
    puzzle: NurikabePuzzle,
    solver_name: str,
    result: EvolutionaryResult,
) -> dict[str, str]:
    return {
        "factor": factor,
        "setting": setting,
        "puzzle_id": puzzle.puzzle_id,
        "rows": str(puzzle.rows),
        "cols": str(puzzle.cols),
        "solver": solver_name,
        "solved": str(result.solved),
        "elapsed_time": f"{result.elapsed_time:.6f}",
        "generations_run": str(result.generations_run),
        "best_penalty": f"{result.best_penalty:.4f}",
        "best_fitness": f"{result.best_fitness:.6f}",
        "stopped_reason": result.stopped_reason,
    }


def run_ablation_study(
    entries: list[tuple[str, NurikabePuzzle]], args: argparse.Namespace
) -> list[dict[str, str]]:
    selected = select_ablation_entries(entries)
    base: dict[str, Any] = {
        "population_size": 80,
        "max_generations": 150,
        "crossover_rate": 0.85,
        "mutation_rate": 0.05,
        "tournament_size": 3,
        "elitism_count": 2,
        "stagnation_limit": 100,
        "time_limit": args.time_limit,
        "seed": args.seed,
    }

    rows: list[dict[str, str]] = []
    total = sum(len(settings) for _, settings in ABLATION_PLAN) * len(selected)
    counter = 0

    for factor, settings in ABLATION_PLAN:
        for setting, value in settings:
            for _, puzzle in selected:
                counter += 1
                solver = ablation_solver(factor, value, base)
                solver_name = "memetic" if isinstance(solver, MemeticSolver) else "genetic"
                result = solver.solve(puzzle)
                row = ablation_row(factor, setting, puzzle, solver_name, result)
                rows.append(row)
                print(
                    f"[ablation {counter}/{total}] {factor:<17} {setting:<22} "
                    f"{puzzle.puzzle_id} ({puzzle.rows}x{puzzle.cols}) {solver_name:<8} "
                    f"solved={row['solved']:<5} penalty={row['best_penalty']} "
                    f"generations={row['generations_run']} time={float(row['elapsed_time']):.3f}s "
                    f"[{row['stopped_reason']}]",
                    flush=True,
                )

    return rows


def save_ablation_study(rows: list[dict[str, str]], results_dir: Path) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    ablation_path = results_dir / "ablation_study.csv"
    with ablation_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=ABLATION_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return ablation_path


def print_summary(
    rows: list[dict[str, str]],
    csv_path: Path,
    json_path: Path,
    ablation_path: Path | None = None,
) -> None:
    print()
    print("=" * 56)
    print(f"{'Solver':<14}{'Solved':>10}{'Verified':>10}{'Avg time (s)':>16}")
    print("-" * 56)
    for solver in SOLVER_NAMES:
        solver_rows = [row for row in rows if row["solver"] == solver]
        if not solver_rows:
            continue
        solved = sum(1 for row in solver_rows if row["solved"] == "True")
        verified = sum(1 for row in solver_rows if row["verified_valid"] == "True")
        average = sum(float(row["elapsed_time"]) for row in solver_rows) / len(solver_rows)
        print(
            f"{solver:<14}{f'{solved}/{len(solver_rows)}':>10}"
            f"{f'{verified}/{len(solver_rows)}':>10}{average:>16.6f}"
        )
    print("=" * 56)
    print(f"Saved: {csv_path}")
    print(f"Saved: {json_path}")
    if ablation_path is not None:
        print(f"Saved: {ablation_path}")


def main() -> None:
    args = parse_args()

    if args.time_limit <= 0:
        print("Error: --time-limit must be positive.", file=sys.stderr)
        sys.exit(1)

    try:
        entries = discover_puzzles(Path(args.data_dir))
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Found {len(entries)} puzzle(s) in {args.data_dir}", flush=True)

    try:
        rows, history = run_benchmarks(entries, args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    results_dir = Path(args.results_dir)
    csv_path, json_path = save_outputs(rows, history, results_dir)

    try:
        ablation_rows = run_ablation_study(entries, args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    ablation_path = save_ablation_study(ablation_rows, results_dir)
    print_summary(rows, csv_path, json_path, ablation_path)


if __name__ == "__main__":
    main()
