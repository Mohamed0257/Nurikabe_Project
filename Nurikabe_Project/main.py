import argparse
import os
import sys
import time
from typing import Any, Optional

from core import (
    PUZZLES,
    count_violations,
    create_grid,
    is_valid,
    parse_puzzle,
    print_grid,
)

try:
    import backtracking
except ImportError:
    backtracking = None

try:
    import ga
except ImportError:
    ga = None

try:
    import ma
except ImportError:
    ma = None


VIOLATION_KEYS = (
    "empty_cells",
    "invalid_values",
    "clue_not_land",
    "pools_2x2",
    "water_splits",
    "water_missing",
    "unnumbered_islands",
    "merged_clue_excess",
    "size_error",
)

ALGO_KEYS = ("bt", "ga", "ma")


def get_solvers() -> dict[str, tuple[str, Any, str]]:
    return {
        "bt": ("Backtracking", backtracking, "backtracking.py"),
        "ga": ("Genetic Algorithm (GA)", ga, "ga.py"),
        "ma": ("Memetic Algorithm (MA)", ma, "ma.py"),
    }


def discover_puzzle_files() -> dict[str, str]:
    found: dict[str, str] = {}
    script_dir = os.path.dirname(os.path.abspath(__file__))
    directories: list[str] = []
    for directory in (
        os.path.join(script_dir, "puzzles"),
        os.path.join(os.getcwd(), "puzzles"),
    ):
        if directory not in directories:
            directories.append(directory)
    for directory in directories:
        if not os.path.isdir(directory):
            continue
        for filename in sorted(os.listdir(directory)):
            if filename.lower().endswith(".txt"):
                display = f"puzzles/{filename}"
                if display not in found:
                    found[display] = os.path.join(directory, filename)
    return found


def load_puzzle_by_choice(
    choice: str,
) -> tuple[str, dict[tuple[int, int], int], int, int]:
    choice = choice.strip()
    if not choice:
        raise ValueError("No puzzle name or path was given.")

    if choice in PUZZLES:
        data = PUZZLES[choice]
        return choice, dict(data["clues"]), int(data["rows"]), int(data["cols"])

    for name, data in PUZZLES.items():
        if name.lower() == choice.lower():
            return name, dict(data["clues"]), int(data["rows"]), int(data["cols"])

    discovered = discover_puzzle_files()
    for display, path in discovered.items():
        basename = os.path.basename(path)
        stem = os.path.splitext(basename)[0]
        if choice in (display, basename, stem):
            clues, rows, cols = parse_puzzle(path)
            return basename, clues, rows, cols

    if os.path.isfile(choice):
        clues, rows, cols = parse_puzzle(choice)
        return os.path.basename(choice), clues, rows, cols

    looks_like_path = (
        choice.lower().endswith(".txt") or os.sep in choice or "/" in choice
    )
    if looks_like_path:
        raise FileNotFoundError(f"Puzzle file not found: '{choice}'")

    available = ", ".join(list(PUZZLES.keys()) + list(discovered.keys()))
    raise ValueError(
        f"Unknown puzzle '{choice}'. Available puzzles: {available}"
    )


def _format_value(value: Any) -> str:
    if isinstance(value, float) and not isinstance(value, bool):
        return f"{value:.4f}"
    return str(value)


def _is_grid_shape_ok(grid: Any, rows: int, cols: int) -> bool:
    if not isinstance(grid, (list, tuple)) or len(grid) != rows:
        return False
    for row in grid:
        if not isinstance(row, (list, tuple)) or len(row) != cols:
            return False
    return True


def run_solver_cli(
    name: str,
    module: Any,
    clues: dict[tuple[int, int], int],
    rows: int,
    cols: int,
    summary: Optional[list[dict[str, Any]]] = None,
) -> None:
    print()
    print("=" * 60)
    print(f"  {name}")
    print("=" * 60)

    if module is None:
        module_file = {
            "Backtracking": "backtracking.py",
            "Genetic Algorithm (GA)": "ga.py",
            "Memetic Algorithm (MA)": "ma.py",
        }.get(name, "the solver module")
        print(f"Solver module '{module_file}' has not been added yet. Skipping.")
        if summary is not None:
            summary.append(
                {
                    "name": name,
                    "status": "not found",
                    "valid": None,
                    "time": None,
                    "success": None,
                    "violations": None,
                }
            )
        return

    start = time.perf_counter()
    try:
        result = module.solve(dict(clues), rows, cols)
    except Exception as exc:
        measured = time.perf_counter() - start
        print(f"Solver crashed after {measured:.4f} s: {type(exc).__name__}: {exc}")
        if summary is not None:
            summary.append(
                {
                    "name": name,
                    "status": "error",
                    "valid": None,
                    "time": measured,
                    "success": None,
                    "violations": None,
                }
            )
        return
    measured = time.perf_counter() - start

    solution: Any = None
    stats: dict[str, Any] = {}
    if isinstance(result, tuple) and len(result) == 2:
        solution, raw_stats = result
        if isinstance(raw_stats, dict):
            stats = raw_stats
    elif isinstance(result, (list, tuple)):
        solution = result

    elapsed = stats.get("time")
    if not isinstance(elapsed, (int, float)) or isinstance(elapsed, bool):
        elapsed = measured

    valid = False
    violations: Optional[dict[str, int]] = None
    shape_ok = _is_grid_shape_ok(solution, rows, cols)
    grid: list[list[int]] = []

    if shape_ok:
        try:
            grid = [[int(v) for v in row] for row in solution]
        except (TypeError, ValueError):
            shape_ok = False

    if shape_ok:
        print()
        print_grid(grid, clues)
        print()
        valid = is_valid(grid, clues)
        violations = count_violations(grid, clues)
    else:
        print("The solver did not return a grid of the expected size.")
        print()

    print(f"Algorithm       : {name}")
    print(f"Elapsed time    : {elapsed:.4f} s")
    print(f"Solver success  : {stats.get('success', 'n/a')}")
    print(f"Validator valid : {valid}")

    extras = [(k, v) for k, v in stats.items() if k not in ("success", "time")]
    if extras:
        print("Stats:")
        for key, value in extras:
            print(f"  {key}: {_format_value(value)}")

    if shape_ok and not valid and violations is not None:
        print("Violations:")
        for key in VIOLATION_KEYS:
            count = violations.get(key, 0)
            if count:
                print(f"  {key}: {count}")
        print(f"  total_violations: {violations['total_violations']}")

    if summary is not None:
        summary.append(
            {
                "name": name,
                "status": "ok" if shape_ok else "no grid",
                "valid": valid,
                "time": elapsed,
                "success": stats.get("success"),
                "violations": violations["total_violations"] if violations else None,
            }
        )


def print_comparison(summary: list[dict[str, Any]]) -> None:
    ran = [row for row in summary if row["status"] != "not found"]
    if not ran:
        print()
        print("No solver modules are available to compare.")
        return
    print()
    print("=" * 60)
    print("  Comparison")
    print("=" * 60)
    header = f"{'Algorithm':<26}{'Valid':<8}{'Success':<9}{'Time (s)':<11}{'Violations'}"
    print(header)
    print("-" * len(header))
    for row in summary:
        if row["status"] == "not found":
            print(f"{row['name']:<26}not found")
            continue
        time_text = f"{row['time']:.4f}" if row["time"] is not None else "-"
        valid_text = "-" if row["valid"] is None else str(row["valid"])
        success_text = "-" if row["success"] is None else str(row["success"])
        violations_text = "-" if row["violations"] is None else str(row["violations"])
        print(
            f"{row['name']:<26}{valid_text:<8}{success_text:<9}"
            f"{time_text:<11}{violations_text}"
        )


def run_algorithms(
    algo: str,
    clues: dict[tuple[int, int], int],
    rows: int,
    cols: int,
) -> None:
    solvers = get_solvers()
    if algo == "all":
        summary: list[dict[str, Any]] = []
        for key in ALGO_KEYS:
            name, module, _ = solvers[key]
            run_solver_cli(name, module, clues, rows, cols, summary)
        print_comparison(summary)
    else:
        name, module, _ = solvers[algo]
        run_solver_cli(name, module, clues, rows, cols)


def _read_line(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        print("Input closed. Exiting.")
        raise SystemExit(0)


def _ask_menu_index(prompt: str, count: int) -> int:
    while True:
        text = _read_line(prompt)
        if text.lower() in ("q", "quit", "exit"):
            print("Goodbye.")
            raise SystemExit(0)
        if text.isdigit() and 1 <= int(text) <= count:
            return int(text) - 1
        print(f"Please enter a number between 1 and {count} (or 'q' to quit).")


def _choose_puzzle_interactive() -> tuple[str, dict[tuple[int, int], int], int, int]:
    while True:
        discovered = discover_puzzle_files()
        options: list[tuple[str, str]] = []
        for name in PUZZLES:
            options.append(("builtin", name))
        for display in discovered:
            options.append(("file", display))

        print()
        print("Select a puzzle:")
        for idx, (kind, label) in enumerate(options, start=1):
            if kind == "builtin":
                data = PUZZLES[label]
                detail = f"{data['rows']}x{data['cols']}, {len(data['clues'])} clues"
                print(f"  {idx}. {label}  ({detail})")
            else:
                print(f"  {idx}. {label}")
        custom_index = len(options) + 1
        print(f"  {custom_index}. Enter a custom .txt file path")

        selected = _ask_menu_index("Puzzle number: ", custom_index)
        try:
            if selected == len(options):
                path = _read_line("Path to puzzle file: ")
                return load_puzzle_by_choice(path)
            return load_puzzle_by_choice(options[selected][1])
        except (ValueError, FileNotFoundError, OSError) as exc:
            print(f"Error: {exc}")


def _choose_algorithm_interactive() -> str:
    solvers = get_solvers()
    print()
    print("Select an algorithm:")
    labels = []
    for idx, key in enumerate(ALGO_KEYS, start=1):
        name, module, _ = solvers[key]
        state = "[available]" if module is not None else "[not found]"
        print(f"  {idx}. {name} {state}")
        labels.append(key)
    print(f"  {len(ALGO_KEYS) + 1}. Run All Available")
    selected = _ask_menu_index("Algorithm number: ", len(ALGO_KEYS) + 1)
    if selected == len(ALGO_KEYS):
        return "all"
    return labels[selected]


def run_cli_interactive(
    puzzle_choice: Optional[str] = None,
    algo_choice: Optional[str] = None,
) -> None:
    if puzzle_choice:
        name, clues, rows, cols = load_puzzle_by_choice(puzzle_choice)
    else:
        name, clues, rows, cols = _choose_puzzle_interactive()

    print()
    print(f"Puzzle: {name} ({rows}x{cols}, {len(clues)} clues)")
    print()
    print_grid(create_grid(rows, cols, clues), clues)

    algo = algo_choice if algo_choice else _choose_algorithm_interactive()
    run_algorithms(algo, clues, rows, cols)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Nurikabe Puzzle Solver (AI310 / CS361 Course Project)"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--cli",
        action="store_true",
        help="run in terminal mode instead of launching the GUI",
    )
    mode.add_argument(
        "--gui",
        action="store_true",
        help="launch the Tkinter GUI (default when no arguments are given)",
    )
    parser.add_argument(
        "--puzzle",
        metavar="NAME_OR_PATH",
        help="built-in puzzle name or path to a .txt puzzle file",
    )
    parser.add_argument(
        "--algo",
        type=str.lower,
        choices=["bt", "ga", "ma", "all"],
        help="solver to run: bt, ga, ma or all",
    )
    return parser


def _launch_gui_or_fallback() -> None:
    try:
        from gui import launch_gui

        launch_gui()
    except Exception as exc:
        print(f"Could not start the GUI ({type(exc).__name__}: {exc}).")
        print("Switching to interactive terminal mode.")
        try:
            run_cli_interactive()
        except (ValueError, FileNotFoundError, OSError) as cli_exc:
            print(f"Error: {cli_exc}", file=sys.stderr)
            sys.exit(1)


def main(argv: Optional[list[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.gui:
        _launch_gui_or_fallback()
        return

    if args.cli or args.puzzle or args.algo:
        try:
            run_cli_interactive(args.puzzle, args.algo)
        except (ValueError, FileNotFoundError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        return

    _launch_gui_or_fallback()


if __name__ == "__main__":
    main()
