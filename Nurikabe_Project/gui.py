import os
import time
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Optional

from core import (
    EMPTY,
    LAND,
    PUZZLES,
    WATER,
    count_violations,
    create_grid,
    is_valid,
    parse_puzzle,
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


BG_APP = "#1e293b"
BG_PANEL = "#273449"
BG_BUTTON = "#334155"
BG_BUTTON_ACTIVE = "#475569"
FG_TEXT = "#e2e8f0"
FG_MUTED = "#94a3b8"
FG_OK = "#4ade80"
FG_BAD = "#f87171"
FG_RUN = "#fbbf24"

COLOR_LAND = "#ffffff"
COLOR_WATER = "#0f172a"
COLOR_EMPTY = "#94a3b8"
COLOR_GRID_LINE = "#475569"
COLOR_CLUE_ON_LAND = "#0f172a"
COLOR_CLUE_ON_WATER = "#f8fafc"
COLOR_CLUE_ERROR = "#dc2626"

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

NEXT_STATE = {EMPTY: WATER, WATER: LAND, LAND: EMPTY}


class NurikabeGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Nurikabe Puzzle Solver")
        self.root.configure(bg=BG_APP)

        self.puzzle_name: str = ""
        self.clues: dict[tuple[int, int], int] = {}
        self.rows: int = 0
        self.cols: int = 0
        self.grid: list[list[int]] = []
        self.cell_size: int = 40
        self.file_map: dict[str, str] = {}
        self.solvers: dict[str, Any] = {
            "Backtracking": backtracking,
            "GA": ga,
            "Memetic (MA)": ma,
        }
        self.solver_buttons: dict[str, tk.Button] = {}

        self.puzzle_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")

        self._build_widgets()
        self._refresh_puzzle_list()

        first = next(iter(PUZZLES))
        self.puzzle_var.set(first)
        self.load_puzzle(first)

    def _make_button(self, parent: tk.Widget, text: str, command) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=BG_BUTTON,
            fg=FG_TEXT,
            activebackground=BG_BUTTON_ACTIVE,
            activeforeground=FG_TEXT,
            disabledforeground=FG_MUTED,
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
        )

    def _build_widgets(self) -> None:
        top = tk.Frame(self.root, bg=BG_APP)
        top.pack(side=tk.TOP, fill=tk.X, padx=12, pady=(12, 4))

        tk.Label(top, text="Puzzle:", bg=BG_APP, fg=FG_TEXT).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        self.puzzle_combo = ttk.Combobox(
            top,
            textvariable=self.puzzle_var,
            state="readonly",
            width=28,
        )
        self.puzzle_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.puzzle_combo.bind("<<ComboboxSelected>>", self._on_puzzle_selected)

        self._make_button(top, "Load File...", self.load_file).pack(
            side=tk.LEFT, padx=4
        )
        self._make_button(top, "Reset", self.reset_puzzle).pack(side=tk.LEFT, padx=4)
        self._make_button(top, "Check", self.check_board).pack(side=tk.LEFT, padx=4)

        solver_bar = tk.Frame(self.root, bg=BG_APP)
        solver_bar.pack(side=tk.TOP, fill=tk.X, padx=12, pady=4)

        tk.Label(solver_bar, text="Solvers:", bg=BG_APP, fg=FG_TEXT).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        labels = {
            "Backtracking": "Run Backtracking",
            "GA": "Run GA",
            "Memetic (MA)": "Run Memetic (MA)",
        }
        for name, label in labels.items():
            module = self.solvers[name]
            button = self._make_button(
                solver_bar,
                label if module is not None else label + " (not found)",
                lambda n=name: self.run_solver(n),
            )
            if module is None:
                button.configure(state=tk.DISABLED, cursor="arrow")
            button.pack(side=tk.LEFT, padx=4)
            self.solver_buttons[name] = button

        self.status_label = tk.Label(
            self.root,
            textvariable=self.status_var,
            bg=BG_APP,
            fg=FG_TEXT,
            anchor="w",
            font=("Helvetica", 11, "bold"),
        )
        self.status_label.pack(side=tk.TOP, fill=tk.X, padx=14, pady=(6, 2))

        body = tk.Frame(self.root, bg=BG_APP)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=12, pady=(4, 12))

        board_frame = tk.Frame(body, bg=BG_PANEL, padx=8, pady=8)
        board_frame.pack(side=tk.LEFT, anchor="n")

        self.canvas = tk.Canvas(
            board_frame,
            width=400,
            height=400,
            bg=BG_PANEL,
            highlightthickness=0,
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_left_click)
        self.canvas.bind("<Button-3>", self._on_right_click)
        self.canvas.bind("<Button-2>", self._on_right_click)

        tk.Label(
            board_frame,
            text="Left click: cycle empty / water / land    Right click: clear",
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=("Helvetica", 9),
        ).pack(pady=(6, 0))

        result_frame = tk.Frame(body, bg=BG_PANEL, padx=8, pady=8)
        result_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(12, 0))

        tk.Label(
            result_frame,
            text="Results",
            bg=BG_PANEL,
            fg=FG_TEXT,
            anchor="w",
            font=("Helvetica", 11, "bold"),
        ).pack(fill=tk.X)

        text_holder = tk.Frame(result_frame, bg=BG_PANEL)
        text_holder.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        scrollbar = tk.Scrollbar(text_holder)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.result_box = tk.Text(
            text_holder,
            width=46,
            height=22,
            bg="#0f172a",
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief=tk.FLAT,
            wrap=tk.WORD,
            font=("Courier", 10),
            yscrollcommand=scrollbar.set,
            state=tk.DISABLED,
        )
        self.result_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.configure(command=self.result_box.yview)

    def _discover_puzzle_files(self) -> dict[str, str]:
        found: dict[str, str] = {}
        base_dirs = []
        script_dir = os.path.dirname(os.path.abspath(__file__))
        for directory in (
            os.path.join(script_dir, "puzzles"),
            os.path.join(os.getcwd(), "puzzles"),
        ):
            if directory not in base_dirs:
                base_dirs.append(directory)
        for directory in base_dirs:
            if not os.path.isdir(directory):
                continue
            for filename in sorted(os.listdir(directory)):
                if filename.lower().endswith(".txt"):
                    display = f"puzzles/{filename}"
                    if display not in found:
                        found[display] = os.path.join(directory, filename)
        return found

    def _refresh_puzzle_list(self) -> None:
        discovered = self._discover_puzzle_files()
        for display, path in discovered.items():
            self.file_map.setdefault(display, path)
        self.puzzle_combo["values"] = list(PUZZLES.keys()) + list(self.file_map.keys())

    def _set_status(self, text: str, color: str = FG_TEXT) -> None:
        self.status_var.set(text)
        self.status_label.configure(fg=color)

    def _set_result(self, text: str) -> None:
        self.result_box.configure(state=tk.NORMAL)
        self.result_box.delete("1.0", tk.END)
        self.result_box.insert(tk.END, text)
        self.result_box.configure(state=tk.DISABLED)
        self.result_box.see("1.0")

    def _on_puzzle_selected(self, _event=None) -> None:
        name = self.puzzle_var.get()
        if not self.load_puzzle(name):
            self.puzzle_var.set(self.puzzle_name)

    def load_puzzle(self, name: str) -> bool:
        try:
            if name in PUZZLES:
                data = PUZZLES[name]
                clues = dict(data["clues"])
                rows = int(data["rows"])
                cols = int(data["cols"])
            elif name in self.file_map:
                clues, rows, cols = parse_puzzle(self.file_map[name])
            else:
                raise ValueError(f"Unknown puzzle: {name}")
            grid = create_grid(rows, cols, clues)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Invalid puzzle", str(exc))
            return False

        self.puzzle_name = name
        self.clues = clues
        self.rows = rows
        self.cols = cols
        self.grid = grid
        self._fit_canvas()
        self.draw_board()
        self._set_status(f"Loaded '{name}' ({rows}x{cols}, {len(clues)} clues)")
        self._set_result("")
        return True

    def load_file(self) -> None:
        initial = os.path.join(os.path.dirname(os.path.abspath(__file__)), "puzzles")
        if not os.path.isdir(initial):
            initial = os.getcwd()
        path = filedialog.askopenfilename(
            title="Open puzzle file",
            initialdir=initial,
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        display = f"file: {os.path.basename(path)}"
        counter = 2
        while display in self.file_map and self.file_map[display] != path:
            display = f"file: {os.path.basename(path)} ({counter})"
            counter += 1
        previous = self.file_map.get(display)
        self.file_map[display] = path
        if self.load_puzzle(display):
            self._refresh_puzzle_list()
            self.puzzle_var.set(display)
        else:
            if previous is None:
                del self.file_map[display]

    def reset_puzzle(self) -> None:
        if not self.clues and not self.rows:
            return
        self.grid = create_grid(self.rows, self.cols, self.clues)
        self.draw_board()
        self._set_status(f"Reset '{self.puzzle_name}'")
        self._set_result("")

    def _fit_canvas(self) -> None:
        screen_h = self.root.winfo_screenheight()
        board_px = max(360, min(620, screen_h - 330))
        longest = max(self.rows, self.cols, 1)
        self.cell_size = max(20, min(80, board_px // longest))
        self.canvas.configure(
            width=self.cols * self.cell_size,
            height=self.rows * self.cell_size,
        )

    def draw_board(self) -> None:
        self.canvas.delete("all")
        size = self.cell_size
        font_size = max(8, int(size * 0.42))
        clue_font = ("Helvetica", font_size, "bold")

        for r in range(self.rows):
            for c in range(self.cols):
                value = self.grid[r][c]
                x0 = c * size
                y0 = r * size
                x1 = x0 + size
                y1 = y0 + size

                if value == LAND:
                    fill = COLOR_LAND
                elif value == WATER:
                    fill = COLOR_WATER
                else:
                    fill = COLOR_EMPTY

                self.canvas.create_rectangle(
                    x0, y0, x1, y1, fill=fill, outline=COLOR_GRID_LINE, width=1
                )

                if (r, c) in self.clues:
                    if value == LAND:
                        text_color = COLOR_CLUE_ON_LAND
                    elif value == WATER:
                        text_color = COLOR_CLUE_ERROR
                    else:
                        text_color = COLOR_CLUE_ON_LAND
                    self.canvas.create_text(
                        x0 + size / 2,
                        y0 + size / 2,
                        text=str(self.clues[(r, c)]),
                        fill=text_color,
                        font=clue_font,
                    )

    def _cell_from_event(self, event) -> Optional[tuple[int, int]]:
        c = event.x // self.cell_size
        r = event.y // self.cell_size
        if 0 <= r < self.rows and 0 <= c < self.cols:
            return r, c
        return None

    def _on_left_click(self, event) -> None:
        cell = self._cell_from_event(event)
        if cell is None or cell in self.clues:
            return
        r, c = cell
        previous = self.grid[r][c]
        self.grid[r][c] = NEXT_STATE.get(previous, EMPTY)
        self.draw_board()
        if previous == EMPTY and not any(
            EMPTY in row for row in self.grid
        ):
            self.check_board()
        else:
            remaining = sum(row.count(EMPTY) for row in self.grid)
            self._set_status(f"Editing '{self.puzzle_name}' - {remaining} empty cells")

    def _on_right_click(self, event) -> None:
        cell = self._cell_from_event(event)
        if cell is None or cell in self.clues:
            return
        r, c = cell
        self.grid[r][c] = EMPTY
        self.draw_board()
        remaining = sum(row.count(EMPTY) for row in self.grid)
        self._set_status(f"Editing '{self.puzzle_name}' - {remaining} empty cells")

    @staticmethod
    def _format_value(value: Any) -> str:
        if isinstance(value, bool):
            return str(value)
        if isinstance(value, float):
            return f"{value:.4f}"
        return str(value)

    @staticmethod
    def _violation_lines(violations: dict[str, int]) -> list[str]:
        lines = []
        for key in VIOLATION_KEYS:
            value = violations.get(key, 0)
            if value:
                lines.append(f"  {key}: {value}")
        return lines

    def check_board(self) -> None:
        valid = is_valid(self.grid, self.clues)
        violations = count_violations(self.grid, self.clues)
        total = violations["total_violations"]

        lines = [
            f"Puzzle: {self.puzzle_name}",
            f"Valid: {valid}",
            f"Total violations: {total}",
        ]
        if not valid:
            breakdown = self._violation_lines(violations)
            if breakdown:
                lines.append("Violation breakdown:")
                lines.extend(breakdown)

        self._set_result("\n".join(lines))
        if valid:
            self._set_status("Solved! The board is a valid Nurikabe solution.", FG_OK)
        else:
            self._set_status(f"Not valid yet - {total} violations", FG_BAD)

    def _set_solver_buttons_state(self, running: bool) -> None:
        for name, button in self.solver_buttons.items():
            if self.solvers[name] is None:
                continue
            button.configure(state=tk.DISABLED if running else tk.NORMAL)

    @staticmethod
    def _is_grid_shape_ok(grid: Any, rows: int, cols: int) -> bool:
        if not isinstance(grid, (list, tuple)) or len(grid) != rows:
            return False
        for row in grid:
            if not isinstance(row, (list, tuple)) or len(row) != cols:
                return False
        return True

    def run_solver(self, name: str) -> None:
        module = self.solvers.get(name)
        if module is None:
            return

        self._set_status(f"Running {name}...", FG_RUN)
        self._set_solver_buttons_state(True)
        self.root.update()

        start = time.perf_counter()
        try:
            result = module.solve(dict(self.clues), self.rows, self.cols)
        except Exception as exc:
            details = traceback.format_exc()
            self._set_solver_buttons_state(False)
            self._set_status(f"{name} failed: {exc}", FG_BAD)
            self._set_result(f"Algorithm: {name}\nError: {exc}\n\n{details}")
            messagebox.showerror(f"{name} error", f"{type(exc).__name__}: {exc}")
            return
        measured = time.perf_counter() - start

        try:
            self._handle_solver_result(name, result, measured)
        except Exception as exc:
            details = traceback.format_exc()
            self._set_status(f"Could not process {name} result: {exc}", FG_BAD)
            self._set_result(f"Algorithm: {name}\nError: {exc}\n\n{details}")
            messagebox.showerror(f"{name} result error", f"{type(exc).__name__}: {exc}")
        finally:
            self._set_solver_buttons_state(False)

    def _handle_solver_result(self, name: str, result: Any, measured: float) -> None:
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

        lines = [f"Algorithm: {name}", f"Puzzle: {self.puzzle_name}"]
        lines.append(f"Solver success: {stats.get('success', 'n/a')}")

        shape_ok = self._is_grid_shape_ok(solution, self.rows, self.cols)
        valid = False
        violations: dict[str, int] = {}

        if shape_ok:
            new_grid = [[int(v) for v in row] for row in solution]
            self.grid = new_grid
            self.draw_board()
            valid = is_valid(new_grid, self.clues)
            violations = count_violations(new_grid, self.clues)
            lines.append(f"Validator is_valid: {valid}")
        else:
            lines.append("Validator is_valid: False (no grid of correct size returned)")

        lines.append(f"Elapsed time: {elapsed:.4f} s")

        extras = [
            (key, value)
            for key, value in stats.items()
            if key not in ("success", "time")
        ]
        if extras:
            lines.append("Stats:")
            for key, value in extras:
                lines.append(f"  {key}: {self._format_value(value)}")

        if shape_ok and not valid:
            lines.append(f"Total violations: {violations['total_violations']}")
            breakdown = self._violation_lines(violations)
            if breakdown:
                lines.append("Violation breakdown:")
                lines.extend(breakdown)

        self._set_result("\n".join(lines))

        if shape_ok and valid:
            self._set_status(f"{name}: valid solution found in {elapsed:.3f} s", FG_OK)
        elif shape_ok:
            self._set_status(
                f"{name}: grid returned but not valid "
                f"({violations['total_violations']} violations)",
                FG_BAD,
            )
        else:
            self._set_status(f"{name}: no usable solution returned", FG_BAD)


def launch_gui() -> None:
    root = tk.Tk()
    NurikabeGUI(root)
    root.mainloop()


if __name__ == "__main__":
    launch_gui()
