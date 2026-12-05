from collections import deque
from typing import Optional

LAND = 0
WATER = 1
EMPTY = -1

PUZZLES: dict[str, dict] = {
    "5x5 Beginner": {
        "rows": 5,
        "cols": 5,
        "clues": {(0, 1): 2, (1, 4): 2, (2, 1): 1, (4, 0): 2, (4, 4): 3},
    },
    "6x6 Classic": {
        "rows": 6,
        "cols": 6,
        "clues": {(0, 4): 1, (2, 2): 2, (2, 5): 4, (3, 1): 4, (4, 3): 4},
    },
    "7x7 Intermediate": {
        "rows": 7,
        "cols": 7,
        "clues": {
            (4, 2): 4,
            (0, 6): 3,
            (5, 3): 3,
            (3, 4): 2,
            (6, 2): 2,
            (1, 2): 3,
            (1, 4): 1,
        },
    },
    "9x10 Assignment PDF": {
        "rows": 9,
        "cols": 10,
        "clues": {
            (0, 0): 2,
            (0, 9): 2,
            (1, 6): 2,
            (2, 1): 2,
            (2, 4): 7,
            (4, 6): 3,
            (4, 8): 3,
            (5, 2): 2,
            (5, 7): 3,
            (6, 0): 2,
            (6, 3): 4,
            (8, 1): 1,
            (8, 6): 2,
            (8, 8): 4,
        },
    },
}


def parse_puzzle(filepath: str) -> tuple[dict[tuple[int, int], int], int, int]:
    rows_tokens: list[list[str]] = []
    with open(filepath, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            rows_tokens.append(line.split())

    if not rows_tokens:
        raise ValueError(f"Puzzle file '{filepath}' is empty.")

    cols = len(rows_tokens[0])
    rows = len(rows_tokens)
    clues: dict[tuple[int, int], int] = {}

    for r, tokens in enumerate(rows_tokens):
        if len(tokens) != cols:
            raise ValueError(
                f"Row {r} has {len(tokens)} columns, expected {cols}."
            )
        for c, token in enumerate(tokens):
            if token == ".":
                continue
            if not token.isdigit():
                raise ValueError(
                    f"Invalid token '{token}' at row {r}, column {c}: "
                    "expected '.' or a non-negative integer."
                )
            value = int(token)
            if value > 0:
                clues[(r, c)] = value

    return clues, rows, cols


def create_grid(
    rows: int,
    cols: int,
    clues: dict[tuple[int, int], int],
    default_fill: int = EMPTY,
) -> list[list[int]]:
    if rows <= 0 or cols <= 0:
        raise ValueError("rows and cols must be positive integers.")
    for (r, c), value in clues.items():
        if not (0 <= r < rows and 0 <= c < cols):
            raise ValueError(
                f"Clue at ({r}, {c}) is out of bounds for a {rows}x{cols} grid."
            )
        if value < 1:
            raise ValueError(
                f"Clue at ({r}, {c}) has invalid value {value}; must be >= 1."
            )
    grid = [[default_fill for _ in range(cols)] for _ in range(rows)]
    for r, c in clues:
        grid[r][c] = LAND
    return grid


def get_neighbors(r: int, c: int, rows: int, cols: int) -> list[tuple[int, int]]:
    neighbors: list[tuple[int, int]] = []
    if r > 0:
        neighbors.append((r - 1, c))
    if r < rows - 1:
        neighbors.append((r + 1, c))
    if c > 0:
        neighbors.append((r, c - 1))
    if c < cols - 1:
        neighbors.append((r, c + 1))
    return neighbors


def bfs_component(
    grid: list[list[int]],
    start_r: int,
    start_c: int,
    allowed_values: tuple[int, ...],
) -> set[tuple[int, int]]:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    if not (0 <= start_r < rows and 0 <= start_c < cols):
        return set()
    if grid[start_r][start_c] not in allowed_values:
        return set()

    component: set[tuple[int, int]] = {(start_r, start_c)}
    queue: deque[tuple[int, int]] = deque([(start_r, start_c)])
    while queue:
        r, c = queue.popleft()
        for nr, nc in get_neighbors(r, c, rows, cols):
            if (nr, nc) not in component and grid[nr][nc] in allowed_values:
                component.add((nr, nc))
                queue.append((nr, nc))
    return component


def get_connected_components(
    grid: list[list[int]], target_value: int
) -> list[set[tuple[int, int]]]:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    visited: set[tuple[int, int]] = set()
    components: list[set[tuple[int, int]]] = []
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == target_value and (r, c) not in visited:
                component = bfs_component(grid, r, c, (target_value,))
                visited |= component
                components.append(component)
    return components


def find_2x2_pools(grid: list[list[int]]) -> list[tuple[int, int]]:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    pools: list[tuple[int, int]] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            if (
                grid[r][c] == WATER
                and grid[r + 1][c] == WATER
                and grid[r][c + 1] == WATER
                and grid[r + 1][c + 1] == WATER
            ):
                pools.append((r, c))
    return pools


def check_water_connectivity(grid: list[list[int]]) -> dict[str, int]:
    components = get_connected_components(grid, WATER)
    water_components = len(components)
    total_water = sum(len(comp) for comp in components)
    largest = max((len(comp) for comp in components), default=0)
    return {
        "water_components": water_components,
        "water_splits": max(0, water_components - 1),
        "isolated_water_cells": total_water - largest if water_components else 0,
    }


def count_water_components(grid: list[list[int]]) -> int:
    return check_water_connectivity(grid)["water_components"]


def evaluate_islands(
    grid: list[list[int]], clues: dict[tuple[int, int], int]
) -> dict[str, int]:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0

    clue_not_land = 0
    for (r, c) in clues:
        if not (0 <= r < rows and 0 <= c < cols) or grid[r][c] != LAND:
            clue_not_land += 1

    components = get_connected_components(grid, LAND)

    cell_to_comp: dict[tuple[int, int], int] = {}
    for idx, comp in enumerate(components):
        for cell in comp:
            cell_to_comp[cell] = idx

    comp_clues: list[list[int]] = [[] for _ in components]
    covered: set[tuple[int, int]] = set()
    for pos, value in clues.items():
        idx = cell_to_comp.get(pos)
        if idx is not None:
            comp_clues[idx].append(value)
            covered.add(pos)

    unnumbered_islands = 0
    unnumbered_cells = 0
    merged_islands = 0
    merged_clue_excess = 0
    wrong_size_islands = 0
    size_error = 0

    for comp, values in zip(components, comp_clues):
        size = len(comp)
        if not values:
            unnumbered_islands += 1
            unnumbered_cells += size
        elif len(values) == 1:
            if size != values[0]:
                wrong_size_islands += 1
            size_error += abs(size - values[0])
        else:
            merged_islands += 1
            merged_clue_excess += len(values) - 1
            size_error += abs(size - sum(values))

    for pos, value in clues.items():
        if pos not in covered:
            size_error += value

    return {
        "clue_not_land": clue_not_land,
        "unnumbered_islands": unnumbered_islands,
        "unnumbered_cells": unnumbered_cells,
        "merged_islands": merged_islands,
        "merged_clue_excess": merged_clue_excess,
        "wrong_size_islands": wrong_size_islands,
        "size_error": size_error,
    }


def count_violations(
    grid: list[list[int]], clues: dict[tuple[int, int], int]
) -> dict[str, int]:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0

    empty_cells = 0
    invalid_values = 0
    for row in grid:
        for value in row:
            if value == EMPTY:
                empty_cells += 1
            elif value != LAND and value != WATER:
                invalid_values += 1

    pools_2x2 = len(find_2x2_pools(grid))
    water_info = check_water_connectivity(grid)
    island_info = evaluate_islands(grid, clues)

    water_components = water_info["water_components"]
    water_splits = water_info["water_splits"]
    isolated_water_cells = water_info["isolated_water_cells"]

    water_needed = (rows * cols) - sum(clues.values())
    water_missing = (
        1 if (water_needed > 0 and water_components == 0 and empty_cells == 0) else 0
    )

    total_violations = (
        empty_cells
        + invalid_values
        + island_info["clue_not_land"]
        + pools_2x2
        + water_splits
        + water_missing
        + island_info["unnumbered_islands"]
        + island_info["merged_clue_excess"]
        + island_info["size_error"]
    )

    return {
        "empty_cells": empty_cells,
        "invalid_values": invalid_values,
        "clue_not_land": island_info["clue_not_land"],
        "pools_2x2": pools_2x2,
        "water_components": water_components,
        "water_splits": water_splits,
        "isolated_water_cells": isolated_water_cells,
        "water_missing": water_missing,
        "unnumbered_islands": island_info["unnumbered_islands"],
        "unnumbered_cells": island_info["unnumbered_cells"],
        "merged_islands": island_info["merged_islands"],
        "merged_clue_excess": island_info["merged_clue_excess"],
        "wrong_size_islands": island_info["wrong_size_islands"],
        "size_error": island_info["size_error"],
        "total_violations": total_violations,
    }


def is_valid(grid: list[list[int]], clues: dict[tuple[int, int], int]) -> bool:
    if not grid or not grid[0]:
        return False
    cols = len(grid[0])
    for row in grid:
        if len(row) != cols:
            return False
        for value in row:
            if value != LAND and value != WATER:
                return False
    return count_violations(grid, clues)["total_violations"] == 0


def print_grid(grid: list[list[int]], clues: dict[tuple[int, int], int]) -> None:
    width = max([1] + [len(str(v)) for v in clues.values()])
    lines: list[str] = []
    for r, row in enumerate(grid):
        cells: list[str] = []
        for c, value in enumerate(row):
            if (r, c) in clues:
                symbol = str(clues[(r, c)]) if value == LAND else "X"
            elif value == LAND:
                symbol = "."
            elif value == WATER:
                symbol = "#"
            else:
                symbol = "?"
            cells.append(symbol.rjust(width))
        lines.append(" ".join(cells))
    print("\n".join(lines))


if __name__ == "__main__":
    demo = PUZZLES["5x5 Beginner"]
    demo_grid = create_grid(demo["rows"], demo["cols"], demo["clues"])
    print_grid(demo_grid, demo["clues"])
