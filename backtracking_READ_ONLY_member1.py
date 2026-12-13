from __future__ import annotations

import sys
import time
from dataclasses import dataclass

import numpy as np

from src.constraints import is_partial_board_consistent, is_valid_solution
from src.puzzle import BLACK, UNKNOWN, WHITE, NurikabePuzzle


@dataclass
class BacktrackingResult:
    solved: bool
    board: np.ndarray | None
    elapsed_time: float
    nodes_explored: int
    pruned_branches: int
    timed_out: bool


class BacktrackingSolver:
    def __init__(self, time_limit: float | None = 30.0) -> None:
        if time_limit is not None and time_limit <= 0:
            raise ValueError(f"time_limit must be positive (got {time_limit}).")
        self.time_limit: float | None = time_limit
        self._puzzle: NurikabePuzzle | None = None
        self._board: np.ndarray = np.empty((0, 0), dtype=np.int8)
        self._cells: list[tuple[int, int]] = []
        self._solution: np.ndarray | None = None
        self._deadline: float | None = None
        self._nodes: int = 0
        self._pruned: int = 0
        self._timed_out: bool = False

    def solve(self, puzzle: NurikabePuzzle) -> BacktrackingResult:
        start = time.perf_counter()
        self._puzzle = puzzle
        self._solution = None
        self._nodes = 0
        self._pruned = 0
        self._timed_out = False
        self._deadline = None if self.time_limit is None else start + self.time_limit
        self._board = puzzle.create_initial_board(UNKNOWN)

        if not is_partial_board_consistent(puzzle, self._board):
            return BacktrackingResult(
                solved=False,
                board=None,
                elapsed_time=time.perf_counter() - start,
                nodes_explored=1,
                pruned_branches=1,
                timed_out=False,
            )

        clue_positions = puzzle.clue_positions
        self._cells = sorted(
            puzzle.unknown_positions,
            key=lambda pos: (
                min(abs(pos[0] - cr) + abs(pos[1] - cc) for cr, cc in clue_positions),
                pos[0],
                pos[1],
            ),
        )

        required_depth = len(self._cells) + 100
        if len(self._cells) > 800 and sys.getrecursionlimit() < required_depth:
            sys.setrecursionlimit(required_depth)

        solved = self._search(0)

        return BacktrackingResult(
            solved=solved,
            board=self._solution if solved else None,
            elapsed_time=time.perf_counter() - start,
            nodes_explored=self._nodes,
            pruned_branches=self._pruned,
            timed_out=self._timed_out,
        )

    def _search(self, index: int) -> bool:
        puzzle = self._puzzle
        assert puzzle is not None

        if self._timed_out:
            return False
        if self._deadline is not None and time.perf_counter() > self._deadline:
            self._timed_out = True
            return False

        if index == len(self._cells):
            if is_valid_solution(puzzle, self._board):
                self._solution = self._board.copy()
                return True
            return False

        r, c = self._cells[index]
        for value in (WHITE, BLACK):
            self._board[r, c] = value
            self._nodes += 1
            if not is_partial_board_consistent(puzzle, self._board, last_move=(r, c)):
                self._pruned += 1
                continue
            if self._search(index + 1):
                return True
            if self._timed_out:
                break
        self._board[r, c] = UNKNOWN
        return False


def solve_backtracking(puzzle: NurikabePuzzle, time_limit: float | None = 30.0) -> BacktrackingResult:
    solver = BacktrackingSolver(time_limit=time_limit)
    return solver.solve(puzzle)
