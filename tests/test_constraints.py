from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from src.constraints import (
    BoardEvaluation,
    evaluate_board,
    find_2x2_water_pools,
    count_2x2_water_pools,
    get_component_at,
    get_connected_components,
    has_2x2_water_pool_at,
    is_partial_board_consistent,
    is_valid_solution,
)
from src.puzzle import (
    BLACK,
    UNKNOWN,
    WHITE,
    NurikabePuzzle,
    from_grid,
    load_puzzles_from_json,
)

DATA_PATH: Path = Path(__file__).resolve().parent.parent / "data" / "5x5_easy.json"


def board_of(rows: list[list[int]]) -> np.ndarray:
    return np.array(rows, dtype=np.int8)


class DatasetTests(unittest.TestCase):
    puzzles: list[NurikabePuzzle]

    @classmethod
    def setUpClass(cls) -> None:
        cls.puzzles = load_puzzles_from_json(DATA_PATH)

    def test_dataset_has_three_5x5_puzzles_with_solutions(self) -> None:
        self.assertEqual(len(self.puzzles), 3)
        for puzzle in self.puzzles:
            self.assertEqual(puzzle.rows, 5)
            self.assertEqual(puzzle.cols, 5)
            self.assertIsNotNone(puzzle.expected_solution)

    def test_expected_solutions_are_valid(self) -> None:
        for puzzle in self.puzzles:
            assert puzzle.expected_solution is not None
            self.assertTrue(is_valid_solution(puzzle, puzzle.expected_solution))

    def test_expected_solutions_have_no_violations(self) -> None:
        for puzzle in self.puzzles:
            assert puzzle.expected_solution is not None
            evaluation = evaluate_board(puzzle, puzzle.expected_solution)
            self.assertIsInstance(evaluation, BoardEvaluation)
            self.assertTrue(evaluation.is_valid)
            self.assertEqual(evaluation.pool_2x2_count, 0)
            self.assertEqual(evaluation.water_components_count, 1)
            self.assertEqual(evaluation.disconnected_water_cells, 0)
            self.assertEqual(evaluation.island_size_error, 0)
            self.assertEqual(evaluation.unnumbered_white_cells, 0)
            self.assertEqual(evaluation.unnumbered_island_count, 0)
            self.assertEqual(evaluation.merged_clue_violations, 0)
            self.assertEqual(evaluation.wrong_clue_cells, 0)
            self.assertEqual(evaluation.white_count_diff, 0)


class ChromosomeTests(unittest.TestCase):
    def test_encode_decode_round_trip(self) -> None:
        for puzzle in load_puzzles_from_json(DATA_PATH):
            assert puzzle.expected_solution is not None
            chromosome = puzzle.encode_board(puzzle.expected_solution)
            self.assertEqual(len(chromosome), len(puzzle.unknown_positions))
            decoded = puzzle.decode_chromosome(chromosome)
            self.assertTrue(np.array_equal(decoded, puzzle.expected_solution))


class ViolationDetectionTests(unittest.TestCase):
    def test_2x2_water_pool(self) -> None:
        puzzle = from_grid([[1, 0, 0], [0, 0, 0], [0, 0, 0]])
        board = board_of([[0, 1, 1], [1, 1, 1], [1, 1, 1]])
        evaluation = evaluate_board(puzzle, board)
        self.assertGreaterEqual(evaluation.pool_2x2_count, 1)
        self.assertFalse(evaluation.is_valid)
        self.assertFalse(is_valid_solution(puzzle, board))

    def test_disconnected_water(self) -> None:
        puzzle = from_grid([[0, 4, 0], [0, 0, 0], [0, 0, 0]])
        board = board_of([[1, 0, 1], [0, 0, 0], [1, 1, 1]])
        evaluation = evaluate_board(puzzle, board)
        self.assertGreaterEqual(evaluation.water_components_count, 2)
        self.assertGreater(evaluation.disconnected_water_cells, 0)
        self.assertFalse(evaluation.is_valid)
        self.assertFalse(is_valid_solution(puzzle, board))

    def test_incorrect_island_size(self) -> None:
        puzzle = from_grid([[2, 0, 0], [0, 0, 0], [0, 0, 0]])
        board = board_of([[0, 0, 1], [1, 0, 1], [1, 1, 1]])
        evaluation = evaluate_board(puzzle, board)
        self.assertGreater(evaluation.island_size_error, 0)
        self.assertFalse(is_valid_solution(puzzle, board))

    def test_unnumbered_white_island(self) -> None:
        puzzle = from_grid([[1, 0, 0], [0, 0, 0], [0, 0, 0]])
        board = board_of([[0, 1, 1], [1, 1, 0], [1, 1, 1]])
        evaluation = evaluate_board(puzzle, board)
        self.assertGreaterEqual(evaluation.unnumbered_island_count, 1)
        self.assertGreaterEqual(evaluation.unnumbered_white_cells, 1)
        self.assertFalse(is_valid_solution(puzzle, board))

    def test_merged_clues(self) -> None:
        puzzle = from_grid([[1, 0, 1], [0, 0, 0], [0, 0, 0]])
        board = board_of([[0, 0, 0], [1, 1, 1], [1, 1, 1]])
        evaluation = evaluate_board(puzzle, board)
        self.assertGreaterEqual(evaluation.merged_clue_violations, 1)
        self.assertFalse(is_valid_solution(puzzle, board))

    def test_wrong_clue_cell(self) -> None:
        puzzle = from_grid([[1, 0], [0, 0]])
        board = board_of([[1, 0], [0, 0]])
        evaluation = evaluate_board(puzzle, board)
        self.assertEqual(evaluation.wrong_clue_cells, 1)
        self.assertFalse(evaluation.is_valid)

    def test_unknown_board_rejected(self) -> None:
        puzzle = from_grid([[2, 0], [0, 0]])
        board = puzzle.create_initial_board(UNKNOWN)
        self.assertFalse(is_valid_solution(puzzle, board))
        with self.assertRaises(ValueError):
            evaluate_board(puzzle, board)

    def test_wrong_shape_rejected(self) -> None:
        puzzle = from_grid([[2, 0], [0, 0]])
        board = board_of([[0, 0, 1], [1, 1, 1]])
        self.assertFalse(is_valid_solution(puzzle, board))
        with self.assertRaises(ValueError):
            evaluate_board(puzzle, board)


class PoolHelperTests(unittest.TestCase):
    def test_count_and_find_pools(self) -> None:
        board = board_of([[1, 1, 0], [1, 1, 0], [0, 0, 0]])
        self.assertEqual(count_2x2_water_pools(board), 1)
        self.assertEqual(find_2x2_water_pools(board), [(0, 0)])

    def test_all_black_board_pool_count(self) -> None:
        board = np.ones((4, 4), dtype=np.int8)
        self.assertEqual(count_2x2_water_pools(board), 9)
        self.assertEqual(len(find_2x2_water_pools(board)), 9)

    def test_has_pool_at(self) -> None:
        board = board_of([[1, 1, 0], [1, 1, 0], [0, 0, 0]])
        self.assertTrue(has_2x2_water_pool_at(board, 0, 0))
        self.assertTrue(has_2x2_water_pool_at(board, 1, 1))
        self.assertFalse(has_2x2_water_pool_at(board, 2, 2))
        with self.assertRaises(ValueError):
            has_2x2_water_pool_at(board, 3, 0)


class ComponentTests(unittest.TestCase):
    def test_connected_components(self) -> None:
        board = board_of([[1, 0, 1], [0, 0, 0], [1, 0, 1]])
        black = get_connected_components(board, BLACK)
        white = get_connected_components(board, WHITE)
        self.assertEqual(len(black), 4)
        self.assertEqual(len(white), 1)
        self.assertEqual(len(white[0]), 5)

    def test_component_at(self) -> None:
        board = board_of([[1, 0, 1], [0, 0, 0], [1, 0, 1]])
        self.assertEqual(sorted(get_component_at(board, 0, 0)), [(0, 0)])
        self.assertEqual(len(get_component_at(board, 1, 1)), 5)
        with self.assertRaises(ValueError):
            get_component_at(board, 3, 3)
        with self.assertRaises(ValueError):
            get_component_at(board, -1, 0)


class PartialBoardPruningTests(unittest.TestCase):
    puzzle: NurikabePuzzle

    @classmethod
    def setUpClass(cls) -> None:
        cls.puzzle = load_puzzles_from_json(DATA_PATH)[0]

    def test_initial_board_is_consistent(self) -> None:
        board = self.puzzle.create_initial_board(UNKNOWN)
        self.assertTrue(is_partial_board_consistent(self.puzzle, board))

    def test_half_filled_valid_board_is_consistent(self) -> None:
        solution = self.puzzle.expected_solution
        assert solution is not None
        board = self.puzzle.create_initial_board(UNKNOWN)
        half = len(self.puzzle.unknown_positions) // 2
        for r, c in self.puzzle.unknown_positions[:half]:
            board[r, c] = solution[r, c]
        self.assertTrue(is_partial_board_consistent(self.puzzle, board))

    def test_every_prefix_of_solution_is_consistent(self) -> None:
        for puzzle in load_puzzles_from_json(DATA_PATH):
            solution = puzzle.expected_solution
            assert solution is not None
            board = puzzle.create_initial_board(UNKNOWN)
            for r, c in puzzle.unknown_positions:
                board[r, c] = solution[r, c]
                self.assertTrue(is_partial_board_consistent(puzzle, board, (r, c)))

    def test_2x2_pool_pruned(self) -> None:
        board = self.puzzle.create_initial_board(UNKNOWN)
        for r, c in ((0, 2), (0, 3), (1, 2), (1, 3)):
            board[r, c] = BLACK
        self.assertFalse(is_partial_board_consistent(self.puzzle, board, (1, 3)))
        self.assertFalse(is_partial_board_consistent(self.puzzle, board, None))

    def test_water_split_pruned(self) -> None:
        puzzle = from_grid([[0, 0, 0], [0, 4, 0], [0, 0, 0]])
        board = puzzle.create_initial_board(UNKNOWN)
        board[0, 0] = BLACK
        board[0, 1] = WHITE
        board[1, 0] = WHITE
        self.assertTrue(is_partial_board_consistent(puzzle, board))
        board[2, 2] = BLACK
        self.assertFalse(is_partial_board_consistent(puzzle, board))

    def test_oversized_island_pruned(self) -> None:
        board = self.puzzle.create_initial_board(UNKNOWN)
        for r, c in ((0, 4), (0, 3), (2, 4)):
            board[r, c] = WHITE
        self.assertFalse(is_partial_board_consistent(self.puzzle, board))

    def test_sealed_undersized_island_pruned(self) -> None:
        board = self.puzzle.create_initial_board(UNKNOWN)
        for r, c in ((0, 4), (2, 4), (1, 3)):
            board[r, c] = BLACK
        self.assertFalse(is_partial_board_consistent(self.puzzle, board))

    def test_merged_clues_pruned(self) -> None:
        board = self.puzzle.create_initial_board(UNKNOWN)
        board[1, 2] = WHITE
        self.assertFalse(is_partial_board_consistent(self.puzzle, board))

    def test_sealed_unnumbered_white_pruned(self) -> None:
        board = self.puzzle.create_initial_board(UNKNOWN)
        board[0, 0] = WHITE
        self.assertTrue(is_partial_board_consistent(self.puzzle, board))
        board[0, 1] = BLACK
        board[1, 0] = BLACK
        self.assertFalse(is_partial_board_consistent(self.puzzle, board))

    def test_clue_cell_not_white_pruned(self) -> None:
        board = self.puzzle.create_initial_board(UNKNOWN)
        board[1, 1] = BLACK
        self.assertFalse(is_partial_board_consistent(self.puzzle, board))

    def test_too_many_black_cells_pruned(self) -> None:
        puzzle = from_grid([[2, 0], [0, 0]])
        board = puzzle.create_initial_board(UNKNOWN)
        board[0, 1] = BLACK
        board[1, 0] = BLACK
        board[1, 1] = BLACK
        self.assertFalse(is_partial_board_consistent(puzzle, board))

    def test_unreachable_island_pruned(self) -> None:
        puzzle = from_grid([[3, 0, 0], [0, 0, 0], [0, 0, 0]])
        board = puzzle.create_initial_board(UNKNOWN)
        board[0, 1] = BLACK
        board[1, 0] = BLACK
        self.assertFalse(is_partial_board_consistent(puzzle, board))


class DynamicSizeTests(unittest.TestCase):
    def test_2x2_horizontal_solution(self) -> None:
        puzzle = from_grid([[2, 0], [0, 0]])
        self.assertTrue(is_valid_solution(puzzle, board_of([[0, 0], [1, 1]])))

    def test_2x2_vertical_solution(self) -> None:
        puzzle = from_grid([[2, 0], [0, 0]])
        self.assertTrue(is_valid_solution(puzzle, board_of([[0, 1], [0, 1]])))

    def test_3x4_rectangular_solution(self) -> None:
        puzzle = from_grid([[2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 3]])
        solution = board_of([[0, 1, 1, 1], [0, 1, 0, 0], [1, 1, 1, 0]])
        self.assertTrue(is_valid_solution(puzzle, solution))
        self.assertEqual(puzzle.total_island_cells, 5)
        self.assertEqual(puzzle.total_water_cells, 7)

    def test_3x4_invalid_board_rejected(self) -> None:
        puzzle = from_grid([[2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 3]])
        board = board_of([[0, 0, 1, 1], [1, 1, 1, 0], [1, 1, 0, 0]])
        self.assertFalse(is_valid_solution(puzzle, board))

    def test_format_board_has_expected_dimensions(self) -> None:
        puzzle = from_grid([[2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 3]])
        text = puzzle.format_board()
        self.assertEqual(len(text.splitlines()), 3)


if __name__ == "__main__":
    unittest.main()
