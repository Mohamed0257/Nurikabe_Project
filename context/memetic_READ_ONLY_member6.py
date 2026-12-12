from typing import Any

import numpy as np

from src.constraints import (
    find_2x2_water_pools,
    get_connected_components,
    has_2x2_water_pool_at,
)
from src.puzzle import BLACK, WHITE, NurikabePuzzle
from src.solvers.genetic import EvolutionaryResult, GeneticSolver

Cell = tuple[int, int]
Component = tuple[set[Cell], list[int]]


def _pool_membership(board: np.ndarray, r: int, c: int) -> int:
    rows, cols = board.shape
    count = 0
    for top in (r - 1, r):
        for left in (c - 1, c):
            if top < 0 or left < 0 or top + 1 >= rows or left + 1 >= cols:
                continue
            if bool((board[top : top + 2, left : left + 2] == BLACK).all()):
                count += 1
    return count


def _neighbors(puzzle: NurikabePuzzle, r: int, c: int) -> list[Cell]:
    return [(int(nr), int(nc)) for nr, nc in puzzle.neighbors(r, c)]


class MemeticSolver(GeneticSolver):
    def __init__(
        self,
        population_size: int = 80,
        max_generations: int = 400,
        crossover_rate: float = 0.85,
        mutation_rate: float = 0.05,
        tournament_size: int = 3,
        elitism_count: int = 2,
        stagnation_limit: int | None = 100,
        time_limit: float | None = 30.0,
        seed: int | None = None,
        repair_passes: int = 2,
        local_search_steps: int = 10,
        selection_method: str = "tournament",
        crossover_method: str = "uniform",
        mutation_method: str = "bit_flip",
        survivor_method: str = "elitist",
    ) -> None:
        super().__init__(
            population_size=population_size,
            max_generations=max_generations,
            crossover_rate=crossover_rate,
            mutation_rate=mutation_rate,
            tournament_size=tournament_size,
            elitism_count=elitism_count,
            stagnation_limit=stagnation_limit,
            time_limit=time_limit,
            seed=seed,
            selection_method=selection_method,
            crossover_method=crossover_method,
            mutation_method=mutation_method,
            survivor_method=survivor_method,
        )
        if repair_passes < 0:
            raise ValueError("repair_passes must be non-negative")
        if local_search_steps < 0:
            raise ValueError("local_search_steps must be non-negative")
        self.repair_passes = repair_passes
        self.local_search_steps = local_search_steps

    def _white_components(
        self, puzzle: NurikabePuzzle, board: np.ndarray
    ) -> list[Component]:
        result: list[Component] = []
        for component in get_connected_components(board, WHITE):
            cells = {(int(r), int(c)) for r, c in component}
            values = [
                int(value) for pos, value in puzzle.clues.items() if pos in cells
            ]
            result.append((cells, values))
        return result

    def _pick_pool_cell(
        self,
        puzzle: NurikabePuzzle,
        board: np.ndarray,
        candidates: list[Cell],
    ) -> Cell:
        memberships = {
            cell: _pool_membership(board, cell[0], cell[1]) for cell in candidates
        }
        top = max(memberships.values())
        leading = [cell for cell in candidates if memberships[cell] == top]
        if len(leading) == 1:
            return leading[0]

        owner: dict[Cell, int] = {}
        undersized: set[int] = set()
        for index, (cells, values) in enumerate(self._white_components(puzzle, board)):
            for cell in cells:
                owner[cell] = index
            if len(values) == 1 and len(cells) < values[0]:
                undersized.add(index)

        def preference(cell: Cell) -> tuple[int, Cell]:
            touching = {
                owner[n] for n in _neighbors(puzzle, cell[0], cell[1]) if n in owner
            }
            helps = len(touching) == 1 and next(iter(touching)) in undersized
            return (0 if helps else 1, cell)

        return min(leading, key=preference)

    def _repair_pools(self, puzzle: NurikabePuzzle, board: np.ndarray) -> None:
        for _ in range(puzzle.rows * puzzle.cols):
            pools = find_2x2_water_pools(board)
            if len(pools) == 0:
                return
            r, c = int(pools[0][0]), int(pools[0][1])
            block = [(r, c), (r, c + 1), (r + 1, c), (r + 1, c + 1)]
            candidates = [
                (y, x)
                for y, x in block
                if not puzzle.is_clue_cell(y, x) and board[y, x] == BLACK
            ]
            if not candidates:
                return
            best = self._pick_pool_cell(puzzle, board, candidates)
            board[best[0], best[1]] = WHITE

    def _repair_unnumbered(self, puzzle: NurikabePuzzle, board: np.ndarray) -> None:
        for cells, values in self._white_components(puzzle, board):
            if values:
                continue
            for r, c in sorted(cells):
                if puzzle.is_clue_cell(r, c):
                    continue
                board[r, c] = BLACK
                if has_2x2_water_pool_at(board, r, c):
                    board[r, c] = WHITE

    def _repair_oversized(self, puzzle: NurikabePuzzle, board: np.ndarray) -> None:
        for cells, values in self._white_components(puzzle, board):
            if len(values) != 1:
                continue
            excess = len(cells) - values[0]
            if excess <= 0:
                continue
            current = set(cells)
            removed = 0
            progress = True
            while removed < excess and progress:
                progress = False
                for r, c in sorted(current):
                    if removed >= excess:
                        break
                    if puzzle.is_clue_cell(r, c):
                        continue
                    white_neighbors = sum(
                        1 for n in _neighbors(puzzle, r, c) if n in current
                    )
                    if white_neighbors != 1:
                        continue
                    board[r, c] = BLACK
                    if has_2x2_water_pool_at(board, r, c):
                        board[r, c] = WHITE
                        continue
                    current.discard((r, c))
                    removed += 1
                    progress = True

    def _find_growth_cell(
        self,
        puzzle: NurikabePuzzle,
        board: np.ndarray,
        island: set[Cell],
    ) -> Cell | None:
        options: list[Cell] = []
        seen: set[Cell] = set()
        for r, c in sorted(island):
            for n in _neighbors(puzzle, r, c):
                if n in seen or n in island:
                    continue
                seen.add(n)
                if puzzle.is_clue_cell(n[0], n[1]) or board[n[0], n[1]] != BLACK:
                    continue
                merges = any(
                    board[m[0], m[1]] == WHITE and m not in island
                    for m in _neighbors(puzzle, n[0], n[1])
                )
                if not merges:
                    options.append(n)
        if not options:
            return None
        options.sort()
        best = options[0]
        best_score = _pool_membership(board, best[0], best[1])
        for cell in options[1:]:
            score = _pool_membership(board, cell[0], cell[1])
            if score > best_score:
                best, best_score = cell, score
        return best

    def _repair_undersized(self, puzzle: NurikabePuzzle, board: np.ndarray) -> None:
        for cells, values in self._white_components(puzzle, board):
            if len(values) != 1:
                continue
            target = values[0]
            island = set(cells)
            while len(island) < target:
                cell = self._find_growth_cell(puzzle, board, island)
                if cell is None:
                    break
                board[cell[0], cell[1]] = WHITE
                island.add(cell)

    def _deterministic_repair(
        self, puzzle: NurikabePuzzle, board: np.ndarray
    ) -> np.ndarray:
        work = board.copy()
        for _ in range(self.repair_passes):
            before = work.copy()
            self._repair_pools(puzzle, work)
            self._repair_unnumbered(puzzle, work)
            self._repair_oversized(puzzle, work)
            self._repair_undersized(puzzle, work)
            if np.array_equal(before, work):
                break
        return work

    def _hill_climb(
        self,
        puzzle: NurikabePuzzle,
        chromosome: np.ndarray,
        rng: np.random.Generator,
    ) -> np.ndarray:
        if self.local_search_steps == 0 or len(chromosome) == 0:
            return chromosome
        current = chromosome.copy()
        current_penalty, _ = self.evaluate_chromosome(puzzle, current)
        if current_penalty == 0.0:
            return current

        remaining = self.local_search_steps
        while remaining > 0:
            order = rng.permutation(len(current))[:remaining]
            improved = False
            for raw_index in order:
                index = int(raw_index)
                current[index] = BLACK - current[index]
                new_penalty, _ = self.evaluate_chromosome(puzzle, current)
                remaining -= 1
                if new_penalty < current_penalty:
                    current_penalty = new_penalty
                    improved = True
                    if current_penalty == 0.0:
                        return current
                else:
                    current[index] = BLACK - current[index]
            if not improved:
                break
        return current

    def _refine_chromosome(
        self,
        puzzle: NurikabePuzzle,
        chromosome: np.ndarray,
        rng: np.random.Generator,
    ) -> np.ndarray:
        if len(chromosome) == 0:
            return chromosome
        original_penalty, original_eval = self.evaluate_chromosome(puzzle, chromosome)
        if original_penalty == 0.0:
            return chromosome

        board = puzzle.decode_chromosome(chromosome)
        repaired_board = self._deterministic_repair(puzzle, board)
        repaired = puzzle.encode_board(repaired_board)
        refined = self._hill_climb(puzzle, repaired, rng)

        final_penalty, final_eval = self.evaluate_chromosome(puzzle, refined)
        if final_penalty < original_penalty:
            return refined
        if (
            final_penalty == original_penalty
            and final_eval.pool_2x2_count <= original_eval.pool_2x2_count
        ):
            return refined
        return chromosome


def solve_memetic(puzzle: NurikabePuzzle, **kwargs: Any) -> EvolutionaryResult:
    solver = MemeticSolver(**kwargs)
    return solver.solve(puzzle)
