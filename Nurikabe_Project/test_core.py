import contextlib
import io
import os
import tempfile
import unittest

from core import (
    EMPTY,
    LAND,
    PUZZLES,
    WATER,
    bfs_component,
    check_water_connectivity,
    count_violations,
    count_water_components,
    create_grid,
    evaluate_islands,
    find_2x2_pools,
    get_connected_components,
    get_neighbors,
    is_valid,
    parse_puzzle,
    print_grid,
)

SOL_5x5 = [
    [0, 0, 1, 1, 1],
    [1, 1, 1, 0, 0],
    [1, 0, 1, 1, 1],
    [1, 1, 1, 0, 0],
    [0, 0, 1, 1, 0],
]

SOL_6x6 = [
    [1, 1, 1, 1, 0, 1],
    [0, 1, 0, 1, 1, 1],
    [0, 1, 0, 1, 0, 0],
    [0, 0, 1, 1, 1, 0],
    [1, 1, 1, 0, 1, 0],
    [1, 0, 0, 0, 1, 1],
]

SOL_7x7 = [
    [1, 1, 0, 1, 1, 1, 0],
    [1, 0, 0, 1, 0, 1, 0],
    [1, 1, 1, 1, 1, 1, 0],
    [1, 0, 0, 1, 0, 0, 1],
    [1, 0, 0, 1, 1, 1, 1],
    [1, 1, 1, 0, 0, 0, 1],
    [1, 0, 0, 1, 1, 1, 1],
]


def copy_grid(grid):
    return [row[:] for row in grid]


def write_temp_file(directory, name, content):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


class TestPuzzleDataAndParser(unittest.TestCase):
    def test_builtin_puzzle_names(self):
        for name in (
            "5x5 Beginner",
            "6x6 Classic",
            "7x7 Intermediate",
            "9x10 Assignment PDF",
        ):
            self.assertIn(name, PUZZLES)

    def test_assignment_puzzle_dimensions(self):
        puzzle = PUZZLES["9x10 Assignment PDF"]
        self.assertEqual(puzzle["rows"], 9)
        self.assertEqual(puzzle["cols"], 10)
        self.assertEqual(len(puzzle["clues"]), 14)

    def test_builtin_clues_within_bounds(self):
        for puzzle in PUZZLES.values():
            for (r, c), value in puzzle["clues"].items():
                self.assertTrue(0 <= r < puzzle["rows"])
                self.assertTrue(0 <= c < puzzle["cols"])
                self.assertGreaterEqual(value, 1)

    def test_parse_valid_file(self):
        content = (
            "# sample puzzle\n"
            "\n"
            ". 2 . 0\n"
            "10 . . .\n"
            "\n"
            "# trailing comment\n"
            ". . 3 .\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "valid.txt", content)
            clues, rows, cols = parse_puzzle(path)
        self.assertEqual(rows, 3)
        self.assertEqual(cols, 4)
        self.assertEqual(clues, {(0, 1): 2, (1, 0): 10, (2, 2): 3})

    def test_parse_with_named_temporary_file(self):
        f = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        )
        try:
            f.write("1 .\n. 2\n")
            f.close()
            clues, rows, cols = parse_puzzle(f.name)
            self.assertEqual((rows, cols), (2, 2))
            self.assertEqual(clues, {(0, 0): 1, (1, 1): 2})
        finally:
            if not f.closed:
                f.close()
            os.remove(f.name)

    def test_parse_multi_digit_clue(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "multi.txt", ". 12\n. .\n")
            clues, rows, cols = parse_puzzle(path)
        self.assertEqual(clues, {(0, 1): 12})
        self.assertEqual((rows, cols), (2, 2))

    def test_parse_zero_treated_as_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "zero.txt", "0 0\n0 3\n")
            clues, rows, cols = parse_puzzle(path)
        self.assertEqual(clues, {(1, 1): 3})

    def test_parse_empty_file_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "empty.txt", "")
            with self.assertRaises(ValueError):
                parse_puzzle(path)

    def test_parse_only_comments_and_blanks_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "comments.txt", "# a\n\n# b\n   \n")
            with self.assertRaises(ValueError):
                parse_puzzle(path)

    def test_parse_ragged_rows_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "ragged.txt", ". 2 .\n. .\n")
            with self.assertRaises(ValueError):
                parse_puzzle(path)

    def test_parse_invalid_letter_token_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "badx.txt", ". X\n. .\n")
            with self.assertRaises(ValueError):
                parse_puzzle(path)

    def test_parse_negative_token_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_temp_file(tmp, "neg.txt", ". -2\n. .\n")
            with self.assertRaises(ValueError):
                parse_puzzle(path)

    def test_create_grid_default_fill_empty(self):
        clues = {(0, 0): 2, (1, 2): 1}
        grid = create_grid(3, 3, clues)
        self.assertEqual(len(grid), 3)
        self.assertTrue(all(len(row) == 3 for row in grid))
        for r in range(3):
            for c in range(3):
                if (r, c) in clues:
                    self.assertEqual(grid[r][c], LAND)
                else:
                    self.assertEqual(grid[r][c], EMPTY)

    def test_create_grid_water_fill(self):
        clues = {(0, 0): 2, (1, 2): 1}
        grid = create_grid(3, 3, clues, default_fill=WATER)
        for r in range(3):
            for c in range(3):
                if (r, c) in clues:
                    self.assertEqual(grid[r][c], LAND)
                else:
                    self.assertEqual(grid[r][c], WATER)

    def test_create_grid_rows_are_independent(self):
        grid = create_grid(3, 3, {})
        grid[0][0] = WATER
        self.assertEqual(grid[1][0], EMPTY)

    def test_create_grid_invalid_dimensions_raise(self):
        with self.assertRaises(ValueError):
            create_grid(0, 3, {})
        with self.assertRaises(ValueError):
            create_grid(3, 0, {})
        with self.assertRaises(ValueError):
            create_grid(-1, 3, {})

    def test_create_grid_out_of_bounds_clue_raises(self):
        with self.assertRaises(ValueError):
            create_grid(3, 3, {(3, 0): 1})
        with self.assertRaises(ValueError):
            create_grid(3, 3, {(0, 3): 1})
        with self.assertRaises(ValueError):
            create_grid(3, 3, {(-1, 0): 1})

    def test_create_grid_invalid_clue_value_raises(self):
        with self.assertRaises(ValueError):
            create_grid(3, 3, {(0, 0): 0})
        with self.assertRaises(ValueError):
            create_grid(3, 3, {(0, 0): -2})


class TestGridHelpers(unittest.TestCase):
    def test_neighbors_corner(self):
        self.assertEqual(
            sorted(get_neighbors(0, 0, 3, 3)),
            [(0, 1), (1, 0)],
        )

    def test_neighbors_edge(self):
        self.assertEqual(
            sorted(get_neighbors(0, 1, 3, 3)),
            [(0, 0), (0, 2), (1, 1)],
        )

    def test_neighbors_interior(self):
        self.assertEqual(
            sorted(get_neighbors(1, 1, 3, 3)),
            [(0, 1), (1, 0), (1, 2), (2, 1)],
        )

    def test_neighbors_single_cell_grid(self):
        self.assertEqual(get_neighbors(0, 0, 1, 1), [])

    def test_bfs_component_land(self):
        grid = [
            [0, 0, 1],
            [1, 0, 1],
            [1, 1, 0],
        ]
        self.assertEqual(
            bfs_component(grid, 0, 0, (LAND,)),
            {(0, 0), (0, 1), (1, 1)},
        )
        self.assertEqual(bfs_component(grid, 2, 2, (LAND,)), {(2, 2)})

    def test_bfs_component_water(self):
        grid = [
            [0, 0, 1],
            [1, 0, 1],
            [1, 1, 0],
        ]
        self.assertEqual(
            bfs_component(grid, 0, 2, (WATER,)),
            {(0, 2), (1, 2)},
        )
        self.assertEqual(
            bfs_component(grid, 1, 0, (WATER,)),
            {(1, 0), (2, 0), (2, 1)},
        )

    def test_bfs_component_multiple_allowed_values(self):
        grid = [
            [0, -1, 1],
            [1, 0, 1],
        ]
        self.assertEqual(
            bfs_component(grid, 0, 0, (LAND, EMPTY)),
            {(0, 0), (0, 1), (1, 1)},
        )

    def test_bfs_component_non_matching_start(self):
        grid = [[0, 1], [1, 0]]
        self.assertEqual(bfs_component(grid, 0, 0, (WATER,)), set())

    def test_bfs_component_out_of_bounds_start(self):
        grid = [[0, 1], [1, 0]]
        self.assertEqual(bfs_component(grid, 5, 5, (LAND,)), set())
        self.assertEqual(bfs_component(grid, -1, 0, (LAND,)), set())
        self.assertEqual(bfs_component(grid, 0, 2, (LAND,)), set())

    def test_bfs_component_is_four_connected_only(self):
        grid = [[0, 1], [1, 0]]
        self.assertEqual(bfs_component(grid, 0, 0, (LAND,)), {(0, 0)})

    def test_connected_components_land(self):
        grid = [
            [0, 1, 0],
            [1, 1, 0],
            [0, 1, 1],
        ]
        components = get_connected_components(grid, LAND)
        self.assertEqual(len(components), 3)
        self.assertIn({(0, 0)}, components)
        self.assertIn({(0, 2), (1, 2)}, components)
        self.assertIn({(2, 0)}, components)

    def test_connected_components_water(self):
        grid = [
            [0, 1, 0],
            [1, 1, 0],
            [0, 1, 1],
        ]
        components = get_connected_components(grid, WATER)
        self.assertEqual(len(components), 1)
        self.assertEqual(
            components[0],
            {(0, 1), (1, 0), (1, 1), (2, 1), (2, 2)},
        )

    def test_connected_components_none(self):
        grid = [[1, 1], [1, 1]]
        self.assertEqual(get_connected_components(grid, LAND), [])

    def test_find_2x2_pools_single(self):
        grid = [
            [0, 0, 0],
            [0, 1, 1],
            [0, 1, 1],
        ]
        self.assertEqual(find_2x2_pools(grid), [(1, 1)])

    def test_find_2x2_pools_overlapping(self):
        grid = [
            [1, 1, 1],
            [1, 1, 1],
        ]
        self.assertEqual(sorted(find_2x2_pools(grid)), [(0, 0), (0, 1)])

    def test_find_2x2_pools_none(self):
        grid = [
            [1, 0, 1],
            [0, 1, 0],
            [1, 0, 1],
        ]
        self.assertEqual(find_2x2_pools(grid), [])

    def test_find_2x2_pools_ignores_empty_cells(self):
        grid = [[1, 1], [1, EMPTY]]
        self.assertEqual(find_2x2_pools(grid), [])

    def test_find_2x2_pools_tiny_grid(self):
        self.assertEqual(find_2x2_pools([[1, 1, 1]]), [])
        self.assertEqual(find_2x2_pools([]), [])

    def test_water_connectivity_single_component(self):
        grid = [
            [1, 1, 0],
            [0, 1, 0],
        ]
        result = check_water_connectivity(grid)
        self.assertEqual(result["water_components"], 1)
        self.assertEqual(result["water_splits"], 0)
        self.assertEqual(result["isolated_water_cells"], 0)

    def test_water_connectivity_two_unequal_components(self):
        grid = [
            [1, 1, 1, 0, 1],
            [0, 0, 0, 0, 0],
        ]
        result = check_water_connectivity(grid)
        self.assertEqual(result["water_components"], 2)
        self.assertEqual(result["water_splits"], 1)
        self.assertEqual(result["isolated_water_cells"], 1)

    def test_water_connectivity_three_components(self):
        grid = [
            [1, 0, 1, 0, 1, 1],
        ]
        result = check_water_connectivity(grid)
        self.assertEqual(result["water_components"], 3)
        self.assertEqual(result["water_splits"], 2)
        self.assertEqual(result["isolated_water_cells"], 2)

    def test_water_connectivity_no_water(self):
        grid = [[0, 0], [0, 0]]
        result = check_water_connectivity(grid)
        self.assertEqual(result["water_components"], 0)
        self.assertEqual(result["water_splits"], 0)
        self.assertEqual(result["isolated_water_cells"], 0)

    def test_count_water_components(self):
        self.assertEqual(count_water_components([[1, 0, 1]]), 2)
        self.assertEqual(count_water_components([[1, 1, 1]]), 1)
        self.assertEqual(count_water_components([[0, 0, 0]]), 0)


class TestValidatorAndViolations(unittest.TestCase):
    def setUp(self):
        self.cases = {
            "5x5 Beginner": SOL_5x5,
            "6x6 Classic": SOL_6x6,
            "7x7 Intermediate": SOL_7x7,
        }

    def clues_for(self, name):
        return PUZZLES[name]["clues"]

    def test_reference_solutions_dimensions(self):
        for name, solution in self.cases.items():
            self.assertEqual(len(solution), PUZZLES[name]["rows"])
            for row in solution:
                self.assertEqual(len(row), PUZZLES[name]["cols"])

    def test_reference_solutions_valid(self):
        for name, solution in self.cases.items():
            clues = self.clues_for(name)
            with self.subTest(puzzle=name):
                self.assertTrue(is_valid(solution, clues))
                self.assertEqual(
                    count_violations(solution, clues)["total_violations"], 0
                )

    def test_reference_solutions_land_total_matches_clues(self):
        for name, solution in self.cases.items():
            clues = self.clues_for(name)
            land = sum(row.count(LAND) for row in solution)
            self.assertEqual(land, sum(clues.values()))

    def test_violation_dict_has_all_keys(self):
        expected = {
            "empty_cells",
            "invalid_values",
            "clue_not_land",
            "pools_2x2",
            "water_components",
            "water_splits",
            "isolated_water_cells",
            "water_missing",
            "unnumbered_islands",
            "unnumbered_cells",
            "merged_islands",
            "merged_clue_excess",
            "wrong_size_islands",
            "size_error",
            "total_violations",
        }
        result = count_violations(SOL_5x5, self.clues_for("5x5 Beginner"))
        self.assertEqual(set(result.keys()), expected)

    def test_empty_cells(self):
        clues = self.clues_for("5x5 Beginner")
        g = copy_grid(SOL_5x5)
        g[0][2] = EMPTY
        result = count_violations(g, clues)
        self.assertEqual(result["empty_cells"], 1)
        self.assertFalse(is_valid(g, clues))
        self.assertGreaterEqual(result["total_violations"], 1)

    def test_invalid_values(self):
        clues = self.clues_for("5x5 Beginner")
        g = copy_grid(SOL_5x5)
        g[0][2] = 99
        result = count_violations(g, clues)
        self.assertEqual(result["invalid_values"], 1)
        self.assertFalse(is_valid(g, clues))

    def test_clue_not_land(self):
        clues = self.clues_for("5x5 Beginner")
        g = copy_grid(SOL_5x5)
        g[2][1] = WATER
        result = count_violations(g, clues)
        self.assertEqual(result["clue_not_land"], 1)
        self.assertFalse(is_valid(g, clues))

    def test_pools_2x2(self):
        grid = [[0, 1, 1], [1, 1, 1], [1, 1, 1]]
        clues = {(0, 0): 1}
        result = count_violations(grid, clues)
        self.assertEqual(result["clue_not_land"], 0)
        self.assertEqual(result["pools_2x2"], 3)
        self.assertGreaterEqual(result["pools_2x2"], 1)
        self.assertFalse(is_valid(grid, clues))

    def test_water_splits(self):
        grid = [[1, 0, 1]]
        clues = {(0, 1): 1}
        result = count_violations(grid, clues)
        self.assertEqual(result["water_components"], 2)
        self.assertEqual(result["water_splits"], 1)
        self.assertEqual(result["isolated_water_cells"], 1)
        self.assertFalse(is_valid(grid, clues))

    def test_water_missing(self):
        grid = [[0, 0], [0, 0]]
        clues = {(0, 0): 1}
        result = count_violations(grid, clues)
        self.assertEqual(result["water_missing"], 1)
        self.assertFalse(is_valid(grid, clues))

    def test_water_missing_not_flagged_while_cells_empty(self):
        grid = [[0, EMPTY], [EMPTY, EMPTY]]
        clues = {(0, 0): 1}
        result = count_violations(grid, clues)
        self.assertEqual(result["water_missing"], 0)

    def test_wrong_size_islands_and_size_error(self):
        clues = self.clues_for("5x5 Beginner")
        g = copy_grid(SOL_5x5)
        g[0][2] = LAND
        result = count_violations(g, clues)
        self.assertGreaterEqual(result["wrong_size_islands"], 1)
        self.assertGreaterEqual(result["size_error"], 1)
        self.assertFalse(is_valid(g, clues))

    def test_unnumbered_islands_and_cells(self):
        grid = [[0, 1, 0], [1, 1, 1], [1, 1, 1]]
        clues = {(0, 0): 1}
        result = count_violations(grid, clues)
        self.assertEqual(result["unnumbered_islands"], 1)
        self.assertEqual(result["unnumbered_cells"], 1)
        self.assertFalse(is_valid(grid, clues))

    def test_merged_islands_and_excess(self):
        grid = [[0, 0, 0]]
        clues = {(0, 0): 1, (0, 2): 1}
        result = count_violations(grid, clues)
        self.assertEqual(result["merged_islands"], 1)
        self.assertEqual(result["merged_clue_excess"], 1)
        self.assertEqual(result["size_error"], 1)
        self.assertFalse(is_valid(grid, clues))

    def test_all_land_valid_edge_case(self):
        grid = [[0, 0], [0, 0]]
        clues = {(0, 0): 4}
        water_needed = 2 * 2 - sum(clues.values())
        self.assertEqual(water_needed, 0)
        result = count_violations(grid, clues)
        self.assertEqual(result["total_violations"], 0)
        self.assertEqual(result["water_missing"], 0)
        self.assertTrue(is_valid(grid, clues))

    def test_clue_missing_from_land_adds_size_error(self):
        grid = [[1, 1, 1]]
        clues = {(0, 1): 2}
        result = evaluate_islands(grid, clues)
        self.assertEqual(result["clue_not_land"], 1)
        self.assertEqual(result["size_error"], 2)

    def test_evaluate_islands_on_valid_solution(self):
        result = evaluate_islands(SOL_5x5, self.clues_for("5x5 Beginner"))
        for key, value in result.items():
            self.assertEqual(value, 0, msg=key)

    def test_ragged_or_empty_grid(self):
        self.assertFalse(is_valid([], {}))
        self.assertFalse(is_valid([[0, 1], [0]], {}))

    def test_empty_row_grid(self):
        self.assertFalse(is_valid([[]], {}))

    def test_is_valid_rejects_empty_marker(self):
        grid = create_grid(2, 2, {(0, 0): 1})
        self.assertFalse(is_valid(grid, {(0, 0): 1}))

    def test_is_valid_rejects_invalid_values(self):
        grid = [[0, 5], [1, 1]]
        self.assertFalse(is_valid(grid, {(0, 0): 1}))

    def test_total_violations_formula(self):
        grid = [[0, 1, 1], [1, 1, 1], [1, 1, 1]]
        clues = {(0, 0): 1}
        r = count_violations(grid, clues)
        expected = (
            r["empty_cells"]
            + r["invalid_values"]
            + r["clue_not_land"]
            + r["pools_2x2"]
            + r["water_splits"]
            + r["water_missing"]
            + r["unnumbered_islands"]
            + r["merged_clue_excess"]
            + r["size_error"]
        )
        self.assertEqual(r["total_violations"], expected)


class TestPrintGrid(unittest.TestCase):
    def capture(self, grid, clues):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            print_grid(grid, clues)
        return buffer.getvalue()

    def test_print_grid_symbols(self):
        grid = [
            [0, 1, EMPTY],
            [0, 0, 1],
        ]
        clues = {(0, 0): 3}
        output = self.capture(grid, clues)
        self.assertIn("3", output)
        self.assertIn(".", output)
        self.assertIn("#", output)
        self.assertIn("?", output)

    def test_print_grid_line_count(self):
        output = self.capture(SOL_5x5, PUZZLES["5x5 Beginner"]["clues"])
        lines = [line for line in output.splitlines() if line.strip()]
        self.assertEqual(len(lines), 5)

    def test_print_grid_clue_numbers_present(self):
        output = self.capture(SOL_5x5, PUZZLES["5x5 Beginner"]["clues"])
        self.assertIn("2", output)
        self.assertIn("1", output)
        self.assertIn("3", output)

    def test_print_grid_two_digit_alignment(self):
        grid = [
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        ]
        clues = {(0, 0): 12}
        output = self.capture(grid, clues)
        lines = output.splitlines()
        self.assertIn("12", lines[0])
        self.assertEqual(len(lines[0]), len(lines[1]))

    def test_print_grid_clue_not_land_marker(self):
        grid = [[1, 1], [1, 1]]
        output = self.capture(grid, {(0, 0): 2})
        self.assertIn("X", output)

    def test_print_grid_returns_none(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            result = print_grid(SOL_5x5, PUZZLES["5x5 Beginner"]["clues"])
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
