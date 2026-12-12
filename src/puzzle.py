from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

UNKNOWN: int = -1
WHITE: int = 0
BLACK: int = 1

_VALID_FILL_VALUES: frozenset[int] = frozenset({UNKNOWN, WHITE, BLACK})


_SYMBOL_WHITE: str = "O"
_SYMBOL_BLACK: str = "#"
_SYMBOL_UNKNOWN: str = "?"
_SYMBOL_EMPTY: str = "."


def _as_int_array(values: Any, what: str) -> np.ndarray:
    try:
        arr = np.asarray(values)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{what} could not be converted to an array: {exc}") from exc
    if arr.dtype == np.bool_:
        arr = arr.astype(np.int8)
    if not np.issubdtype(arr.dtype, np.integer):
        raise ValueError(f"{what} must contain integers only (got dtype {arr.dtype}).")
    return arr


@dataclass(eq=False)
class NurikabePuzzle:

    puzzle_id: str
    name: str
    rows: int
    cols: int
    clue_grid: np.ndarray
    expected_solution: np.ndarray | None = None

    clues: dict[tuple[int, int], int] = field(init=False)
    clue_positions: list[tuple[int, int]] = field(init=False)
    unknown_positions: list[tuple[int, int]] = field(init=False)
    total_island_cells: int = field(init=False)
    total_water_cells: int = field(init=False)

    _unknown_rows: np.ndarray = field(init=False, repr=False)
    _unknown_cols: np.ndarray = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.rows <= 0 or self.cols <= 0:
            raise ValueError(
                f"rows and cols must be positive (got rows={self.rows}, cols={self.cols})."
            )

        grid = _as_int_array(self.clue_grid, "clue_grid")
        if grid.ndim != 2:
            raise ValueError(f"clue_grid must be 2D (got {grid.ndim}D).")
        if grid.shape != (self.rows, self.cols):
            raise ValueError(
                f"clue_grid shape {grid.shape} does not match "
                f"(rows, cols) = ({self.rows}, {self.cols})."
            )
        if (grid < 0).any():
            raise ValueError("clue_grid must not contain negative numbers.")
        self.clue_grid = grid.astype(np.int32, copy=True)

        self.clues = {}
        self.clue_positions = []
        self.unknown_positions = []
        for r in range(self.rows):
            for c in range(self.cols):
                value = int(self.clue_grid[r, c])
                if value > 0:
                    self.clues[(r, c)] = value
                    self.clue_positions.append((r, c))
                else:
                    self.unknown_positions.append((r, c))

        if not self.clues:
            raise ValueError("Puzzle must contain at least one clue.")

        self.total_island_cells = sum(self.clues.values())
        if self.total_island_cells > self.rows * self.cols:
            raise ValueError(
                f"Sum of clues ({self.total_island_cells}) exceeds the number of "
                f"cells ({self.rows * self.cols})."
            )
        self.total_water_cells = self.rows * self.cols - self.total_island_cells

        self._unknown_rows = np.fromiter(
            (r for r, _ in self.unknown_positions), dtype=np.intp, count=len(self.unknown_positions)
        )
        self._unknown_cols = np.fromiter(
            (c for _, c in self.unknown_positions), dtype=np.intp, count=len(self.unknown_positions)
        )

        if self.expected_solution is not None:
            sol = _as_int_array(self.expected_solution, "expected_solution")
            if sol.ndim != 2:
                raise ValueError(f"expected_solution must be 2D (got {sol.ndim}D).")
            if sol.shape != (self.rows, self.cols):
                raise ValueError(
                    f"expected_solution shape {sol.shape} does not match "
                    f"(rows, cols) = ({self.rows}, {self.cols})."
                )
            if not np.isin(sol, (WHITE, BLACK)).all():
                raise ValueError("expected_solution must contain only 0 (WHITE) and 1 (BLACK).")
            for r, c in self.clue_positions:
                if sol[r, c] != WHITE:
                    raise ValueError(
                        f"expected_solution has a non-WHITE value at clue cell ({r}, {c})."
                    )
            self.expected_solution = sol.astype(np.int8, copy=True)

    def create_initial_board(self, fill_unknown_with: int = UNKNOWN) -> np.ndarray:
        if fill_unknown_with not in _VALID_FILL_VALUES:
            raise ValueError(
                f"fill_unknown_with must be one of {sorted(_VALID_FILL_VALUES)} "
                f"(got {fill_unknown_with})."
            )
        board = np.full((self.rows, self.cols), fill_unknown_with, dtype=np.int8)
        for r, c in self.clue_positions:
            board[r, c] = WHITE
        return board

    def decode_chromosome(self, chromosome: Sequence[int] | np.ndarray) -> np.ndarray:
        genes = _as_int_array(chromosome, "chromosome")
        if genes.ndim != 1:
            raise ValueError(f"chromosome must be 1D (got {genes.ndim}D).")
        expected_len = len(self.unknown_positions)
        if genes.shape[0] != expected_len:
            raise ValueError(
                f"chromosome length {genes.shape[0]} does not match the number of "
                f"unknown cells ({expected_len})."
            )
        if not np.isin(genes, (WHITE, BLACK)).all():
            raise ValueError("chromosome must contain only 0 (WHITE) and 1 (BLACK).")

        board = self.create_initial_board(WHITE)
        board[self._unknown_rows, self._unknown_cols] = genes.astype(np.int8)
        return board

    def encode_board(self, board: np.ndarray) -> np.ndarray:
        arr = _as_int_array(board, "board")
        if arr.shape != (self.rows, self.cols):
            raise ValueError(
                f"board shape {arr.shape} does not match (rows, cols) = "
                f"({self.rows}, {self.cols})."
            )
        genes = arr[self._unknown_rows, self._unknown_cols]
        if not np.isin(genes, (WHITE, BLACK)).all():
            raise ValueError(
                "board contains non-binary values (e.g. UNKNOWN) at non-clue cells."
            )
        return genes.astype(np.int8)

    def _check_bounds(self, r: int, c: int) -> None:
        if not (0 <= r < self.rows and 0 <= c < self.cols):
            raise ValueError(
                f"Cell ({r}, {c}) is outside the {self.rows}x{self.cols} grid."
            )

    def neighbors(self, r: int, c: int) -> list[tuple[int, int]]:
        self._check_bounds(r, c)
        result: list[tuple[int, int]] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < self.rows and 0 <= nc < self.cols:
                result.append((nr, nc))
        return result

    def is_clue_cell(self, r: int, c: int) -> bool:
        self._check_bounds(r, c)
        return bool(self.clue_grid[r, c] > 0)

    def format_board(self, board: np.ndarray | None = None) -> str:
        cells: list[list[str]] = []
        if board is None:
            for r in range(self.rows):
                cells.append(
                    [
                        str(int(self.clue_grid[r, c])) if self.clue_grid[r, c] > 0 else _SYMBOL_EMPTY
                        for c in range(self.cols)
                    ]
                )
        else:
            arr = _as_int_array(board, "board")
            if arr.shape != (self.rows, self.cols):
                raise ValueError(
                    f"board shape {arr.shape} does not match (rows, cols) = "
                    f"({self.rows}, {self.cols})."
                )
            symbols = {WHITE: _SYMBOL_WHITE, BLACK: _SYMBOL_BLACK, UNKNOWN: _SYMBOL_UNKNOWN}
            for r in range(self.rows):
                row: list[str] = []
                for c in range(self.cols):
                    if self.clue_grid[r, c] > 0:
                        row.append(str(int(self.clue_grid[r, c])))
                        continue
                    value = int(arr[r, c])
                    if value not in symbols:
                        raise ValueError(f"Invalid board value {value} at ({r}, {c}).")
                    row.append(symbols[value])
                cells.append(row)

        width = max(len(cell) for row in cells for cell in row)
        return "\n".join(" ".join(cell.rjust(width) for cell in row) for row in cells)


def from_grid(
    grid: list[list[int]] | np.ndarray,
    puzzle_id: str = "custom",
    name: str = "Custom Puzzle",
    expected_solution: list[list[int]] | np.ndarray | None = None,
) -> NurikabePuzzle:
    arr = _as_int_array(grid, "grid")
    if arr.ndim != 2:
        raise ValueError(f"grid must be 2D (got {arr.ndim}D).")
    rows, cols = arr.shape
    return NurikabePuzzle(
        puzzle_id=puzzle_id,
        name=name,
        rows=int(rows),
        cols=int(cols),
        clue_grid=arr,
        expected_solution=expected_solution,
    )


def _puzzle_from_dict(data: Any, index: int) -> NurikabePuzzle:
    if not isinstance(data, dict):
        raise ValueError(f"Puzzle #{index} must be a JSON object.")
    if "grid" not in data:
        raise ValueError(f"Puzzle #{index} is missing the required key 'grid'.")

    puzzle_id = str(data.get("id", f"puzzle_{index + 1}"))
    name = str(data.get("name", puzzle_id))
    label = f"Puzzle '{puzzle_id}'"

    try:
        grid = _as_int_array(data["grid"], "grid")
        if grid.ndim != 2:
            raise ValueError(f"grid must be 2D (got {grid.ndim}D).")
        rows = int(data.get("rows", grid.shape[0]))
        cols = int(data.get("cols", grid.shape[1]))
        return NurikabePuzzle(
            puzzle_id=puzzle_id,
            name=name,
            rows=rows,
            cols=cols,
            clue_grid=grid,
            expected_solution=data.get("expected_solution"),
        )
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{label} is invalid: {exc}") from exc


def load_puzzles_from_json(file_path: str | Path) -> list[NurikabePuzzle]:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Puzzle file not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"{path}: the JSON root must be an object.")

    if "puzzles" in data:
        entries = data["puzzles"]
        if not isinstance(entries, list):
            raise ValueError(f"{path}: 'puzzles' must be a list.")
        return [_puzzle_from_dict(entry, i) for i, entry in enumerate(entries)]

    if "grid" in data:
        return [_puzzle_from_dict(data, 0)]

    raise ValueError(f"{path}: expected a 'puzzles' list or a top-level 'grid'.")


def load_single_puzzle_from_json(
    file_path: str | Path, puzzle_id: str | None = None
) -> NurikabePuzzle:
    puzzles = load_puzzles_from_json(file_path)
    if not puzzles:
        raise ValueError(f"No puzzles found in {file_path}.")
    if puzzle_id is None:
        return puzzles[0]
    for puzzle in puzzles:
        if puzzle.puzzle_id == puzzle_id:
            return puzzle
    available = ", ".join(p.puzzle_id for p in puzzles)
    raise ValueError(f"Puzzle id '{puzzle_id}' not found in {file_path} (available: {available}).")


def save_puzzle_to_json(
    puzzle: NurikabePuzzle,
    file_path: str | Path,
    dataset_name: str = "Custom Nurikabe Dataset",
    difficulty: str = "custom",
) -> None:
    entry: dict[str, Any] = {
        "id": puzzle.puzzle_id,
        "name": puzzle.name,
        "rows": puzzle.rows,
        "cols": puzzle.cols,
        "grid": puzzle.clue_grid.tolist(),
    }
    if puzzle.expected_solution is not None:
        entry["expected_solution"] = puzzle.expected_solution.tolist()

    payload = {
        "dataset_name": dataset_name,
        "difficulty": difficulty,
        "puzzles": [entry],
    }

    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
