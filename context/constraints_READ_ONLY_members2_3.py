from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

from src.puzzle import BLACK, UNKNOWN, WHITE, NurikabePuzzle

_DIRECTIONS: tuple[tuple[int, int], ...] = ((-1, 0), (1, 0), (0, -1), (0, 1))


@dataclass
class BoardEvaluation:
    is_valid: bool
    pool_2x2_count: int
    water_components_count: int
    disconnected_water_cells: int
    island_size_error: int
    unnumbered_white_cells: int
    unnumbered_island_count: int
    merged_clue_violations: int
    wrong_clue_cells: int
    white_count_diff: int


def _flood(
    grid: list[list[int]],
    start: tuple[int, int],
    value: int,
    visited: list[list[bool]],
) -> list[tuple[int, int]]:
    rows = len(grid)
    cols = len(grid[0])
    sr, sc = start
    visited[sr][sc] = True
    component: list[tuple[int, int]] = [start]
    queue: deque[tuple[int, int]] = deque([start])
    while queue:
        r, c = queue.popleft()
        for dr, dc in _DIRECTIONS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not visited[nr][nc] and grid[nr][nc] == value:
                visited[nr][nc] = True
                component.append((nr, nc))
                queue.append((nr, nc))
    return component


def get_connected_components(board: np.ndarray, target_value: int) -> list[list[tuple[int, int]]]:
    grid = board.tolist()
    rows, cols = board.shape
    visited = [[False] * cols for _ in range(rows)]
    components: list[list[tuple[int, int]]] = []
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == target_value and not visited[r][c]:
                components.append(_flood(grid, (r, c), target_value, visited))
    return components


def get_component_at(board: np.ndarray, start_r: int, start_c: int) -> list[tuple[int, int]]:
    rows, cols = board.shape
    if not (0 <= start_r < rows and 0 <= start_c < cols):
        raise ValueError(f"Cell ({start_r}, {start_c}) is outside the {rows}x{cols} board.")
    grid = board.tolist()
    visited = [[False] * cols for _ in range(rows)]
    return _flood(grid, (start_r, start_c), grid[start_r][start_c], visited)


def count_2x2_water_pools(board: np.ndarray) -> int:
    black = board == BLACK
    if black.shape[0] < 2 or black.shape[1] < 2:
        return 0
    pools = black[:-1, :-1] & black[1:, :-1] & black[:-1, 1:] & black[1:, 1:]
    return int(pools.sum())


def find_2x2_water_pools(board: np.ndarray) -> list[tuple[int, int]]:
    black = board == BLACK
    if black.shape[0] < 2 or black.shape[1] < 2:
        return []
    pools = black[:-1, :-1] & black[1:, :-1] & black[:-1, 1:] & black[1:, 1:]
    return [(int(r), int(c)) for r, c in zip(*np.nonzero(pools))]


def has_2x2_water_pool_at(board: np.ndarray, r: int, c: int) -> bool:
    rows, cols = board.shape
    if not (0 <= r < rows and 0 <= c < cols):
        raise ValueError(f"Cell ({r}, {c}) is outside the {rows}x{cols} board.")
    for top in (r - 1, r):
        if top < 0 or top + 1 >= rows:
            continue
        for left in (c - 1, c):
            if left < 0 or left + 1 >= cols:
                continue
            if (
                board[top, left] == BLACK
                and board[top, left + 1] == BLACK
                and board[top + 1, left] == BLACK
                and board[top + 1, left + 1] == BLACK
            ):
                return True
    return False


def _has_binary_values(board: np.ndarray) -> bool:
    return bool(np.isin(board, (WHITE, BLACK)).all())


def evaluate_board(puzzle: NurikabePuzzle, board: np.ndarray) -> BoardEvaluation:
    if board.shape != (puzzle.rows, puzzle.cols):
        raise ValueError(
            f"board shape {board.shape} does not match ({puzzle.rows}, {puzzle.cols})."
        )
    if not _has_binary_values(board):
        raise ValueError("board must contain only WHITE (0) and BLACK (1) values.")

    wrong_clue_cells = sum(1 for pos in puzzle.clue_positions if board[pos] != WHITE)
    pool_2x2_count = count_2x2_water_pools(board)

    water_components = get_connected_components(board, BLACK)
    water_components_count = len(water_components)
    black_total = int((board == BLACK).sum())
    if water_components_count <= 1:
        disconnected_water_cells = 0
    else:
        disconnected_water_cells = black_total - max(len(comp) for comp in water_components)

    unnumbered_island_count = 0
    unnumbered_white_cells = 0
    island_size_error = 0
    merged_clue_violations = 0
    for comp in get_connected_components(board, WHITE):
        inside = [puzzle.clues[pos] for pos in comp if pos in puzzle.clues]
        if not inside:
            unnumbered_island_count += 1
            unnumbered_white_cells += len(comp)
        elif len(inside) == 1:
            island_size_error += abs(len(comp) - inside[0])
        else:
            merged_clue_violations += len(inside) - 1
            island_size_error += abs(len(comp) - sum(inside))

    white_total = int(board.size) - black_total
    white_count_diff = abs(white_total - puzzle.total_island_cells)
    expected_water_components = 1 if puzzle.total_water_cells > 0 else 0

    is_valid = (
        wrong_clue_cells == 0
        and pool_2x2_count == 0
        and unnumbered_island_count == 0
        and merged_clue_violations == 0
        and island_size_error == 0
        and water_components_count == expected_water_components
    )

    return BoardEvaluation(
        is_valid=is_valid,
        pool_2x2_count=pool_2x2_count,
        water_components_count=water_components_count,
        disconnected_water_cells=disconnected_water_cells,
        island_size_error=island_size_error,
        unnumbered_white_cells=unnumbered_white_cells,
        unnumbered_island_count=unnumbered_island_count,
        merged_clue_violations=merged_clue_violations,
        wrong_clue_cells=wrong_clue_cells,
        white_count_diff=white_count_diff,
    )


def is_valid_solution(puzzle: NurikabePuzzle, board: np.ndarray) -> bool:
    if board.shape != (puzzle.rows, puzzle.cols):
        return False
    if not _has_binary_values(board):
        return False
    return evaluate_board(puzzle, board).is_valid


def _islands_consistent(puzzle: NurikabePuzzle, grid: list[list[int]]) -> bool:
    rows, cols = puzzle.rows, puzzle.cols
    visited = [[False] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] != WHITE or visited[r][c]:
                continue
            component = _flood(grid, (r, c), WHITE, visited)
            targets = [puzzle.clues[pos] for pos in component if pos in puzzle.clues]
            if len(targets) > 1:
                return False
            if targets and len(component) > targets[0]:
                return False
            sealed = True
            for cr, cc in component:
                for dr, dc in _DIRECTIONS:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == UNKNOWN:
                        sealed = False
                        break
                if not sealed:
                    break
            if sealed:
                if not targets or len(component) != targets[0]:
                    return False
    return True


def _water_still_connectable(grid: list[list[int]], black_total: int, rows: int, cols: int) -> bool:
    if black_total == 0:
        return True
    start: tuple[int, int] | None = None
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == BLACK:
                start = (r, c)
                break
        if start is not None:
            break
    if start is None:
        return True
    seen = [[False] * cols for _ in range(rows)]
    seen[start[0]][start[1]] = True
    queue: deque[tuple[int, int]] = deque([start])
    reached_black = 1
    while queue:
        r, c = queue.popleft()
        for dr, dc in _DIRECTIONS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not seen[nr][nc] and grid[nr][nc] != WHITE:
                seen[nr][nc] = True
                if grid[nr][nc] == BLACK:
                    reached_black += 1
                queue.append((nr, nc))
    return reached_black == black_total


def _clue_reachable(grid: list[list[int]], start: tuple[int, int], target: int, rows: int, cols: int) -> bool:
    seen = [[False] * cols for _ in range(rows)]
    seen[start[0]][start[1]] = True
    queue: deque[tuple[int, int]] = deque([start])
    reached = 1
    if reached >= target:
        return True
    while queue:
        r, c = queue.popleft()
        for dr, dc in _DIRECTIONS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not seen[nr][nc] and grid[nr][nc] != BLACK:
                seen[nr][nc] = True
                reached += 1
                if reached >= target:
                    return True
                queue.append((nr, nc))
    return False


def is_partial_board_consistent(
    puzzle: NurikabePuzzle,
    board: np.ndarray,
    last_move: tuple[int, int] | None = None,
) -> bool:
    rows, cols = puzzle.rows, puzzle.cols
    if board.shape != (rows, cols):
        raise ValueError(f"board shape {board.shape} does not match ({rows}, {cols}).")
    if not np.isin(board, (UNKNOWN, WHITE, BLACK)).all():
        return False

    for pos in puzzle.clue_positions:
        if board[pos] != WHITE:
            return False

    white_total = int((board == WHITE).sum())
    black_total = int((board == BLACK).sum())
    if white_total > puzzle.total_island_cells or black_total > puzzle.total_water_cells:
        return False

    if last_move is not None and board[last_move] == BLACK:
        if has_2x2_water_pool_at(board, last_move[0], last_move[1]):
            return False
    elif count_2x2_water_pools(board) > 0:
        return False

    grid = board.tolist()

    if not _islands_consistent(puzzle, grid):
        return False

    if not _water_still_connectable(grid, black_total, rows, cols):
        return False

    for pos, target in puzzle.clues.items():
        if not _clue_reachable(grid, pos, target, rows, cols):
            return False

    return True
