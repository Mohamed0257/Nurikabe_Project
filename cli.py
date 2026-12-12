import argparse
import sys
from pathlib import Path

from src.constraints import is_valid_solution
from src.puzzle import (
    NurikabePuzzle,
    from_grid,
    load_puzzles_from_json,
    load_single_puzzle_from_json,
)
from src.solvers.backtracking import BacktrackingResult, BacktrackingSolver
from src.solvers.genetic import EvolutionaryResult, GeneticSolver
from src.solvers.memetic import MemeticSolver

SolverResult = BacktrackingResult | EvolutionaryResult

SOLVER_ORDER: tuple[str, ...] = ("backtracking", "genetic", "memetic")
SOLVER_LABELS: dict[str, str] = {
    "backtracking": "Backtracking Search",
    "genetic": "Genetic Algorithm (GA)",
    "memetic": "Memetic Algorithm (MA)",
}
DATA_DIR = Path(__file__).resolve().parent / "data"
RULE = "=" * 64
THIN_RULE = "-" * 64


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Nurikabe Puzzle Solver - command-line interface"
    )
    parser.add_argument("--file", type=str, default=None, help="path to a JSON puzzle file")
    parser.add_argument("--id", type=str, default=None, help="puzzle_id inside the JSON file")
    parser.add_argument(
        "--solver",
        type=str,
        choices=["backtracking", "genetic", "memetic", "all"],
        default="all",
        help="solver to run",
    )
    parser.add_argument("--time-limit", type=float, default=30.0, help="time limit in seconds")
    parser.add_argument("--population", type=int, default=80, help="GA/MA population size")
    parser.add_argument("--generations", type=int, default=400, help="GA/MA maximum generations")
    parser.add_argument("--seed", type=int, default=None, help="random seed for GA/MA")
    return parser


def run_solver(
    key: str,
    puzzle: NurikabePuzzle,
    time_limit: float,
    population: int,
    generations: int,
    seed: int | None,
) -> SolverResult:
    if key == "backtracking":
        return BacktrackingSolver(time_limit=time_limit).solve(puzzle)
    if key == "genetic":
        return GeneticSolver(
            population_size=population,
            max_generations=generations,
            time_limit=time_limit,
            seed=seed,
        ).solve(puzzle)
    if key == "memetic":
        return MemeticSolver(
            population_size=population,
            max_generations=generations,
            time_limit=time_limit,
            seed=seed,
        ).solve(puzzle)
    raise ValueError(f"Unknown solver: {key}")


def status_text(result: SolverResult) -> str:
    if result.solved:
        return "SOLVED"
    if isinstance(result, BacktrackingResult):
        return "TIMED OUT" if result.timed_out else "NOT SOLVED"
    return "TIMED OUT" if result.stopped_reason == "time_limit" else "NOT SOLVED"


def extra_metric(result: SolverResult) -> str:
    if isinstance(result, BacktrackingResult):
        return f"nodes={result.nodes_explored}"
    return f"gens={result.generations_run}, penalty={result.best_penalty:.2f}"


def print_puzzle(puzzle: NurikabePuzzle) -> None:
    print()
    print(RULE)
    print(f"Puzzle : {puzzle.name} [{puzzle.puzzle_id}]")
    print(f"Size   : {puzzle.rows} x {puzzle.cols}")
    print(RULE)
    print(puzzle.format_board())


def print_result(puzzle: NurikabePuzzle, key: str, result: SolverResult) -> None:
    print()
    print(THIN_RULE)
    print(f"Solver  : {SOLVER_LABELS[key]}")
    print(f"Status  : {status_text(result)}")
    print(f"Elapsed : {result.elapsed_time:.4f} s")

    if isinstance(result, BacktrackingResult):
        print(f"Nodes explored  : {result.nodes_explored}")
        print(f"Pruned branches : {result.pruned_branches}")
        print(f"Timed out       : {result.timed_out}")
    else:
        print(f"Generations run : {result.generations_run}")
        print(f"Best penalty    : {result.best_penalty:.4f}")
        print(f"Best fitness    : {result.best_fitness:.4f}")
        print(f"Stopped reason  : {result.stopped_reason}")

    if result.board is None:
        if isinstance(result, BacktrackingResult):
            print("Board           : none returned by Backtracking (no solution found).")
        else:
            print("Board           : none returned by the solver.")
    else:
        verified = is_valid_solution(puzzle, result.board)
        print(f"Verified valid  : {'YES' if verified else 'NO'}")
        print()
        print(puzzle.format_board(result.board))
    print(THIN_RULE)


def print_summary(entries: list[tuple[str, SolverResult]]) -> None:
    print()
    print(RULE)
    print("Comparison")
    print(RULE)
    print(f"{'Solver':<26}{'Solved':<9}{'Time (s)':<12}Extra Metric")
    print(THIN_RULE)
    for key, result in entries:
        solved = "Yes" if result.solved else "No"
        print(
            f"{SOLVER_LABELS[key]:<26}{solved:<9}"
            f"{result.elapsed_time:<12.4f}{extra_metric(result)}"
        )
    print(RULE)


def run_selected(
    puzzle: NurikabePuzzle,
    keys: tuple[str, ...],
    time_limit: float,
    population: int,
    generations: int,
    seed: int | None,
) -> None:
    entries: list[tuple[str, SolverResult]] = []
    for key in keys:
        result = run_solver(key, puzzle, time_limit, population, generations, seed)
        print_result(puzzle, key, result)
        entries.append((key, result))
    if len(entries) > 1:
        print_summary(entries)


def run_direct(args: argparse.Namespace) -> int:
    try:
        puzzle = load_single_puzzle_from_json(Path(args.file), args.id)
        print_puzzle(puzzle)
        keys = SOLVER_ORDER if args.solver == "all" else (args.solver,)
        run_selected(
            puzzle,
            keys,
            args.time_limit,
            args.population,
            args.generations,
            args.seed,
        )
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


def ask_text(message: str) -> str:
    return input(message).strip()


def ask_choice(message: str, count: int) -> int:
    while True:
        text = ask_text(message)
        if text.isdigit() and 1 <= int(text) <= count:
            return int(text) - 1
        print(f"Please enter a number between 1 and {count}.")


def ask_positive_int(message: str) -> int:
    while True:
        text = ask_text(message)
        if text.isdigit() and int(text) >= 1:
            return int(text)
        print("Please enter a positive whole number.")


def ask_grid_row(index: int, cols: int) -> list[int]:
    while True:
        parts = ask_text(f"Row {index + 1}: ").split()
        if len(parts) != cols:
            print(f"Expected {cols} values separated by spaces, got {len(parts)}.")
            continue
        if not all(part.isdigit() for part in parts):
            print("Use only whole numbers: 0 = blank, a positive number = clue.")
            continue
        return [int(part) for part in parts]


def read_custom_puzzle() -> NurikabePuzzle:
    rows = ask_positive_int("Number of rows: ")
    cols = ask_positive_int("Number of columns: ")
    print("Enter each row as space-separated integers (0 = blank, >0 = clue).")
    grid = [ask_grid_row(index, cols) for index in range(rows)]
    return from_grid(grid)


def choose_puzzle(puzzles: list[NurikabePuzzle]) -> NurikabePuzzle:
    if not puzzles:
        raise ValueError("The selected file contains no puzzles.")
    if len(puzzles) == 1:
        return puzzles[0]
    print()
    print("Puzzles in this file:")
    for index, puzzle in enumerate(puzzles, start=1):
        print(
            f"  {index}. {puzzle.puzzle_id} - {puzzle.name} "
            f"({puzzle.rows} x {puzzle.cols})"
        )
    return puzzles[ask_choice("Puzzle number: ", len(puzzles))]


def discover_data_files() -> list[Path]:
    if not DATA_DIR.is_dir():
        return []
    return sorted(DATA_DIR.glob("*.json"), key=lambda path: path.name.lower())


def select_puzzle_source() -> NurikabePuzzle | None:
    files = discover_data_files()
    print()
    print(RULE)
    print("Select a puzzle source")
    print(RULE)
    for index, path in enumerate(files, start=1):
        print(f"  {index}. {path.name}")
    custom_file = len(files) + 1
    custom_grid = len(files) + 2
    exit_option = len(files) + 3
    print(f"  {custom_file}. Enter a custom JSON file path")
    print(f"  {custom_grid}. Enter a custom puzzle grid")
    print(f"  {exit_option}. Exit")

    selected = ask_choice("Your choice: ", exit_option) + 1
    if selected == exit_option:
        return None
    if selected == custom_grid:
        return read_custom_puzzle()
    if selected == custom_file:
        raw = ask_text("Path to JSON file: ")
        return choose_puzzle(load_puzzles_from_json(Path(raw).expanduser()))
    return choose_puzzle(load_puzzles_from_json(files[selected - 1]))


def choose_solver_keys() -> tuple[str, ...]:
    print()
    print("Select a solver:")
    print("  1) Backtracking Search")
    print("  2) Genetic Algorithm (GA)")
    print("  3) Memetic Algorithm (MA)")
    print("  4) Run All 3 & Compare")
    selected = ask_choice("Your choice: ", 4)
    if selected == 3:
        return SOLVER_ORDER
    return (SOLVER_ORDER[selected],)


def run_interactive(args: argparse.Namespace) -> int:
    print(RULE)
    print("Nurikabe Puzzle Solver - interactive mode")
    print(RULE)
    try:
        while True:
            try:
                puzzle = select_puzzle_source()
                if puzzle is None:
                    print("Goodbye.")
                    return 0
                print_puzzle(puzzle)
                keys = choose_solver_keys()
                run_selected(
                    puzzle,
                    keys,
                    args.time_limit,
                    args.population,
                    args.generations,
                    args.seed,
                )
            except (ValueError, FileNotFoundError, OSError) as exc:
                print(f"Error: {exc}")
    except (KeyboardInterrupt, EOFError):
        print()
        print("Exiting. Goodbye.")
        return 0


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.file is not None:
        sys.exit(run_direct(args))
    sys.exit(run_interactive(args))


if __name__ == "__main__":
    main()
