import unittest
from pathlib import Path

import numpy as np

from src.constraints import count_2x2_water_pools, is_valid_solution
from src.puzzle import BLACK, WHITE, NurikabePuzzle, from_grid, load_puzzles_from_json
from src.solvers.backtracking import (
    BacktrackingResult,
    BacktrackingSolver,
    solve_backtracking,
)
from src.solvers.genetic import EvolutionaryResult, GeneticSolver, solve_genetic
from src.solvers.memetic import MemeticSolver, solve_memetic

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "5x5_easy.json"

SEED = 42
VALID_STOP_REASONS = {"solved", "max_generations", "stagnation", "time_limit"}

GRID_2X2 = [[2, 0], [0, 0]]
GRID_3X3 = [[3, 0, 0], [0, 0, 0], [0, 0, 1]]
GRID_UNSOLVABLE = [[1, 1], [0, 0]]
GRID_1X1 = [[1]]


def load_easy_puzzles() -> list[NurikabePuzzle]:
    return list(load_puzzles_from_json(DATA_FILE))


def small_puzzles() -> list[tuple[str, NurikabePuzzle]]:
    return [
        ("2x2", from_grid(GRID_2X2)),
        ("3x3", from_grid(GRID_3X3)),
    ]


def is_non_increasing(history: list[float]) -> bool:
    return all(history[i] >= history[i + 1] for i in range(len(history) - 1))


class TestBacktrackingSolver(unittest.TestCase):
    puzzles: list[NurikabePuzzle]

    @classmethod
    def setUpClass(cls) -> None:
        cls.puzzles = load_easy_puzzles()

    def assert_solved_correctly(
        self, puzzle: NurikabePuzzle, result: BacktrackingResult
    ) -> None:
        self.assertTrue(result.solved)
        self.assertFalse(result.timed_out)
        self.assertIsNotNone(result.board)
        self.assertTrue(is_valid_solution(puzzle, result.board))
        self.assertTrue(np.array_equal(result.board, puzzle.expected_solution))
        self.assertGreater(result.nodes_explored, 0)
        self.assertGreaterEqual(result.pruned_branches, 0)
        self.assertGreaterEqual(result.elapsed_time, 0.0)

    def test_data_file_contains_three_puzzles(self) -> None:
        self.assertEqual(len(self.puzzles), 3)

    def test_solver_class_solves_easy_puzzles(self) -> None:
        for index, puzzle in enumerate(self.puzzles):
            with self.subTest(puzzle=index):
                result = BacktrackingSolver(time_limit=30.0).solve(puzzle)
                self.assertIsInstance(result, BacktrackingResult)
                self.assert_solved_correctly(puzzle, result)

    def test_convenience_function_solves_easy_puzzles(self) -> None:
        for index, puzzle in enumerate(self.puzzles):
            with self.subTest(puzzle=index):
                result = solve_backtracking(puzzle, time_limit=30.0)
                self.assertIsInstance(result, BacktrackingResult)
                self.assert_solved_correctly(puzzle, result)

    def test_solves_dynamic_2x2_puzzle(self) -> None:
        puzzle = from_grid(GRID_2X2)
        result = solve_backtracking(puzzle)
        self.assertTrue(result.solved)
        self.assertFalse(result.timed_out)
        self.assertIsNotNone(result.board)
        self.assertEqual(result.board.shape, (2, 2))
        self.assertTrue(is_valid_solution(puzzle, result.board))

    def test_solves_dynamic_3x3_puzzle(self) -> None:
        puzzle = from_grid(GRID_3X3)
        result = BacktrackingSolver().solve(puzzle)
        self.assertTrue(result.solved)
        self.assertIsNotNone(result.board)
        self.assertTrue(is_valid_solution(puzzle, result.board))

    def test_unsolvable_puzzle_is_reported_cleanly(self) -> None:
        puzzle = from_grid(GRID_UNSOLVABLE)
        result = solve_backtracking(puzzle)
        self.assertFalse(result.solved)
        self.assertIsNone(result.board)
        self.assertFalse(result.timed_out)
        self.assertGreaterEqual(result.pruned_branches, 1)

    def test_invalid_time_limit_rejected_by_class(self) -> None:
        for value in (0, -1):
            with self.subTest(time_limit=value):
                with self.assertRaises(ValueError):
                    BacktrackingSolver(time_limit=value)

    def test_invalid_time_limit_rejected_by_function(self) -> None:
        puzzle = from_grid(GRID_2X2)
        for value in (0, -1):
            with self.subTest(time_limit=value):
                with self.assertRaises(ValueError):
                    solve_backtracking(puzzle, time_limit=value)


class TestGeneticSolver(unittest.TestCase):
    puzzles: list[NurikabePuzzle]

    @classmethod
    def setUpClass(cls) -> None:
        cls.puzzles = load_easy_puzzles()

    def assert_fully_solved(
        self, puzzle: NurikabePuzzle, result: EvolutionaryResult
    ) -> None:
        self.assertTrue(result.solved)
        self.assertEqual(result.best_penalty, 0.0)
        self.assertEqual(result.best_fitness, 1.0)
        self.assertEqual(result.stopped_reason, "solved")
        self.assertIsNotNone(result.board)
        self.assertTrue(is_valid_solution(puzzle, result.board))

    def test_solver_class_solves_small_puzzles(self) -> None:
        for label, puzzle in small_puzzles():
            with self.subTest(puzzle=label):
                solver = GeneticSolver(
                    population_size=60, max_generations=150, seed=SEED
                )
                self.assert_fully_solved(puzzle, solver.solve(puzzle))

    def test_convenience_function_solves_small_puzzles(self) -> None:
        for label, puzzle in small_puzzles():
            with self.subTest(puzzle=label):
                result = solve_genetic(
                    puzzle, population_size=60, max_generations=150, seed=SEED
                )
                self.assert_fully_solved(puzzle, result)

    def test_same_seed_gives_same_result(self) -> None:
        puzzle = self.puzzles[0]
        first = solve_genetic(
            puzzle, population_size=30, max_generations=10, seed=SEED
        )
        second = solve_genetic(
            puzzle, population_size=30, max_generations=10, seed=SEED
        )
        self.assertEqual(first.penalty_history, second.penalty_history)
        self.assertEqual(first.generations_run, second.generations_run)

    def test_result_structure_on_easy_puzzle(self) -> None:
        puzzle = self.puzzles[0]
        solver = GeneticSolver(population_size=40, max_generations=30, seed=SEED)
        result = solver.solve(puzzle)
        self.assertIsInstance(result, EvolutionaryResult)
        self.assertIsNotNone(result.board)
        assert result.board is not None
        self.assertEqual(result.board.shape, (5, 5))
        self.assertEqual(len(result.penalty_history), result.generations_run + 1)
        self.assertTrue(is_non_increasing(list(result.penalty_history)))
        self.assertAlmostEqual(
            result.best_fitness, 1.0 / (1.0 + result.best_penalty)
        )
        self.assertIn(result.stopped_reason, VALID_STOP_REASONS)
        self.assertGreaterEqual(result.elapsed_time, 0.0)

    def test_invalid_parameters_rejected(self) -> None:
        cases: list[dict[str, int | float]] = [
            {"population_size": 1},
            {"population_size": 0},
            {"max_generations": 0},
            {"crossover_rate": 1.5},
            {"mutation_rate": -0.1},
            {"population_size": 10, "elitism_count": 10},
            {"stagnation_limit": 0},
            {"time_limit": 0.0},
            {"time_limit": -1.0},
        ]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    GeneticSolver(**kwargs)


class TestMemeticSolver(unittest.TestCase):
    puzzles: list[NurikabePuzzle]

    @classmethod
    def setUpClass(cls) -> None:
        cls.puzzles = load_easy_puzzles()

    def assert_fully_solved(
        self, puzzle: NurikabePuzzle, result: EvolutionaryResult
    ) -> None:
        self.assertTrue(result.solved)
        self.assertEqual(result.best_penalty, 0.0)
        self.assertEqual(result.best_fitness, 1.0)
        self.assertIsNotNone(result.board)
        self.assertTrue(is_valid_solution(puzzle, result.board))

    def test_deterministic_repair_removes_pools(self) -> None:
        grid = [[0] * 4 for _ in range(4)]
        grid[0][0] = 1
        puzzle = from_grid(grid)
        board = np.full((4, 4), WHITE, dtype=np.int8)
        board[1:3, 1:3] = BLACK
        original = board.copy()
        self.assertGreaterEqual(count_2x2_water_pools(board), 1)

        repaired = MemeticSolver(seed=SEED)._deterministic_repair(puzzle, board)

        self.assertEqual(count_2x2_water_pools(repaired), 0)
        for r, c in puzzle.clues:
            self.assertEqual(repaired[r, c], WHITE)
        self.assertTrue(np.array_equal(board, original))

    def test_deterministic_repair_on_fully_black_board(self) -> None:
        grid = [[0] * 4 for _ in range(4)]
        grid[0][0] = 1
        puzzle = from_grid(grid)
        board = np.full((4, 4), BLACK, dtype=np.int8)
        board[0, 0] = WHITE

        repaired = MemeticSolver(seed=SEED)._deterministic_repair(puzzle, board)

        self.assertEqual(count_2x2_water_pools(repaired), 0)
        self.assertEqual(repaired[0, 0], WHITE)

    def test_solver_class_solves_small_puzzles(self) -> None:
        for label, puzzle in small_puzzles():
            with self.subTest(puzzle=label):
                solver = MemeticSolver(
                    population_size=40, max_generations=100, seed=SEED
                )
                self.assert_fully_solved(puzzle, solver.solve(puzzle))

    def test_convenience_function_solves_small_puzzles(self) -> None:
        for label, puzzle in small_puzzles():
            with self.subTest(puzzle=label):
                result = solve_memetic(
                    puzzle, population_size=40, max_generations=100, seed=SEED
                )
                self.assert_fully_solved(puzzle, result)

    def test_result_structure_on_easy_puzzle(self) -> None:
        puzzle = self.puzzles[0]
        solver = MemeticSolver(population_size=60, max_generations=120, seed=SEED)
        result = solver.solve(puzzle)
        self.assertIsInstance(result, EvolutionaryResult)
        self.assertIsNotNone(result.board)
        assert result.board is not None
        self.assertEqual(result.board.shape, (5, 5))
        self.assertTrue(is_non_increasing(list(result.penalty_history)))
        self.assertEqual(len(result.penalty_history), result.generations_run + 1)
        self.assertIn(result.stopped_reason, VALID_STOP_REASONS)

    def test_trivial_1x1_puzzle_with_all_solvers(self) -> None:
        puzzle = from_grid(GRID_1X1)
        expected = np.array([[WHITE]])
        results = {
            "backtracking": solve_backtracking(puzzle),
            "genetic": solve_genetic(puzzle, seed=SEED),
            "memetic": solve_memetic(puzzle, seed=SEED),
        }
        for name, result in results.items():
            with self.subTest(solver=name):
                self.assertTrue(result.solved)
                self.assertIsNotNone(result.board)
                self.assertEqual(result.board.shape, (1, 1))
                self.assertTrue(np.array_equal(result.board, expected))

    def test_negative_repair_passes_rejected(self) -> None:
        with self.assertRaises(ValueError):
            MemeticSolver(repair_passes=-1)

    def test_negative_local_search_steps_rejected(self) -> None:
        with self.assertRaises(ValueError):
            MemeticSolver(local_search_steps=-1)

    def test_zero_repair_and_search_settings_are_accepted(self) -> None:
        solver = MemeticSolver(repair_passes=0, local_search_steps=0, seed=SEED)
        self.assertEqual(solver.repair_passes, 0)
        self.assertEqual(solver.local_search_steps, 0)


if __name__ == "__main__":
    unittest.main()
