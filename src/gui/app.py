import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable

import numpy as np

from src.constraints import is_valid_solution
from src.puzzle import (
    BLACK,
    UNKNOWN,
    WHITE,
    NurikabePuzzle,
    from_grid,
    load_puzzles_from_json,
)
from src.solvers.backtracking import BacktrackingResult, BacktrackingSolver
from src.solvers.genetic import EvolutionaryResult, GeneticSolver
from src.solvers.memetic import MemeticSolver

SolverResult = BacktrackingResult | EvolutionaryResult
AnySolver = BacktrackingSolver | GeneticSolver | MemeticSolver
Params = tuple[float, int, int, int | None]
QueueItem = tuple[str, dict[str, SolverResult] | str]

SOLVER_ORDER: tuple[str, ...] = ("backtracking", "genetic", "memetic")
SOLVER_LABELS: dict[str, str] = {
    "backtracking": "Backtracking Search",
    "genetic": "Genetic Algorithm (GA)",
    "memetic": "Memetic Algorithm (MA)",
}
SHORT_LABELS: dict[str, str] = {
    "backtracking": "BT",
    "genetic": "GA",
    "memetic": "MA",
}
PREVIEW_PRIORITY: tuple[str, ...] = ("memetic", "backtracking", "genetic")

COLOR_UNKNOWN = "#E5E7EB"
COLOR_WHITE = "#FFFFFF"
COLOR_BLACK = "#1E293B"
COLOR_BORDER = "#94A3B8"
COLOR_FRAME = "#334155"
COLOR_CLUE_TEXT = "#0F172A"
COLOR_CANVAS_BG = "#F1F5F9"
COLOR_HINT = "#64748B"

MAX_CUSTOM_SIZE = 20
POLL_INTERVAL_MS = 100
CANVAS_MARGIN = 16
MIN_CELL_SIZE = 4

JSON_FILE_TYPES = [("JSON files", "*.json"), ("All files", "*.*")]


def puzzle_label(source: str, puzzle: NurikabePuzzle) -> str:
    return f"[{source}] {puzzle.puzzle_id} - {puzzle.name} ({puzzle.rows}x{puzzle.cols})"


def clue_value(puzzle: NurikabePuzzle, r: int, c: int) -> int | None:
    value = puzzle.clues.get((r, c))
    return None if value is None else int(value)


def cell_fill(value: int) -> str:
    if value == BLACK:
        return COLOR_BLACK
    if value == WHITE:
        return COLOR_WHITE
    return COLOR_UNKNOWN


def status_text(result: SolverResult) -> str:
    if result.solved:
        return "SOLVED"
    if isinstance(result, BacktrackingResult):
        return "TIMED OUT" if result.timed_out else "NOT SOLVED"
    return "TIMED OUT" if result.stopped_reason == "time_limit" else "NOT SOLVED"


def build_solver(
    key: str,
    time_limit: float,
    population: int,
    generations: int,
    seed: int | None,
) -> AnySolver:
    if key == "backtracking":
        return BacktrackingSolver(time_limit=time_limit)
    if key == "genetic":
        return GeneticSolver(
            population_size=population,
            max_generations=generations,
            time_limit=time_limit,
            seed=seed,
        )
    if key == "memetic":
        return MemeticSolver(
            population_size=population,
            max_generations=generations,
            time_limit=time_limit,
            seed=seed,
        )
    raise ValueError(f"Unknown solver: {key}")


class CustomPuzzleDialog(tk.Toplevel):
    def __init__(
        self,
        parent: tk.Misc,
        on_load: Callable[[NurikabePuzzle], None],
    ) -> None:
        super().__init__(parent)
        self.title("Custom Puzzle")
        self.transient(parent)
        self.on_load = on_load
        self.rows_var = tk.StringVar(value="5")
        self.cols_var = tk.StringVar(value="5")
        self.cell_vars: list[list[tk.StringVar]] = []

        top = ttk.Frame(self, padding=10)
        top.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top, text="Rows:").grid(row=0, column=0, padx=(0, 4))
        ttk.Entry(top, textvariable=self.rows_var, width=5).grid(row=0, column=1)
        ttk.Label(top, text="Cols:").grid(row=0, column=2, padx=(12, 4))
        ttk.Entry(top, textvariable=self.cols_var, width=5).grid(row=0, column=3)
        ttk.Button(top, text="Create Grid", command=self.create_grid).grid(
            row=0, column=4, padx=(12, 0)
        )

        ttk.Label(
            self,
            text="Leave a cell blank for 0 (unknown). Enter a positive number for a clue.",
            foreground=COLOR_HINT,
        ).pack(side=tk.TOP, anchor="w", padx=10)

        holder = ttk.Frame(self, padding=10)
        holder.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)

        self.scroll_canvas = tk.Canvas(holder, highlightthickness=0, width=200, height=120)
        self.scroll_canvas.grid(row=0, column=0, sticky="nsew")
        y_scroll = ttk.Scrollbar(
            holder, orient=tk.VERTICAL, command=self.scroll_canvas.yview
        )
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll = ttk.Scrollbar(
            holder, orient=tk.HORIZONTAL, command=self.scroll_canvas.xview
        )
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.scroll_canvas.configure(
            yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set
        )

        self.grid_frame = ttk.Frame(self.scroll_canvas)
        self.scroll_canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")

        bottom = ttk.Frame(self, padding=10)
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Button(bottom, text="Cancel", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(bottom, text="Load Puzzle", command=self.load_puzzle).pack(
            side=tk.RIGHT, padx=(0, 8)
        )

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.create_grid()
        self.grab_set()

    def read_dimension(self, text: str, name: str) -> int:
        value = text.strip()
        if not value.isdigit():
            raise ValueError(f"{name} must be a whole number between 1 and {MAX_CUSTOM_SIZE}.")
        number = int(value)
        if not 1 <= number <= MAX_CUSTOM_SIZE:
            raise ValueError(f"{name} must be between 1 and {MAX_CUSTOM_SIZE}.")
        return number

    def create_grid(self) -> None:
        try:
            rows = self.read_dimension(self.rows_var.get(), "Rows")
            cols = self.read_dimension(self.cols_var.get(), "Cols")
        except ValueError as exc:
            messagebox.showerror("Invalid size", str(exc), parent=self)
            return

        for child in self.grid_frame.winfo_children():
            child.destroy()
        self.cell_vars = []
        for r in range(rows):
            row_vars: list[tk.StringVar] = []
            for c in range(cols):
                var = tk.StringVar(value="")
                entry = ttk.Entry(
                    self.grid_frame, textvariable=var, width=3, justify=tk.CENTER
                )
                entry.grid(row=r, column=c, padx=1, pady=1)
                row_vars.append(var)
            self.cell_vars.append(row_vars)

        self.update_idletasks()
        width = self.grid_frame.winfo_reqwidth()
        height = self.grid_frame.winfo_reqheight()
        self.scroll_canvas.configure(
            width=min(width, 640),
            height=min(height, 400),
            scrollregion=(0, 0, width, height),
        )

    def read_grid(self) -> list[list[int]]:
        if not self.cell_vars:
            raise ValueError("Create the grid first.")
        grid: list[list[int]] = []
        has_clue = False
        for r, row_vars in enumerate(self.cell_vars):
            row: list[int] = []
            for c, var in enumerate(row_vars):
                text = var.get().strip()
                if text == "":
                    row.append(0)
                    continue
                if not text.isdigit():
                    raise ValueError(
                        f"Cell ({r + 1}, {c + 1}) must be empty or a whole number."
                    )
                value = int(text)
                if value > 0:
                    has_clue = True
                row.append(value)
            grid.append(row)
        if not has_clue:
            raise ValueError("The puzzle needs at least one clue (a number greater than 0).")
        return grid

    def load_puzzle(self) -> None:
        try:
            puzzle = from_grid(self.read_grid())
        except ValueError as exc:
            messagebox.showerror("Invalid puzzle", str(exc), parent=self)
            return
        self.on_load(puzzle)
        self.destroy()


class NurikabeApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Nurikabe AI Solver (Backtracking | GA | MA)")
        self.root.geometry("960x680")
        self.root.minsize(960, 680)

        self.entries: list[tuple[str, NurikabePuzzle]] = []
        self.puzzle: NurikabePuzzle | None = None
        self.board: np.ndarray | None = None
        self.results: dict[str, SolverResult] = {}
        self.running = False
        self.result_queue: queue.Queue[QueueItem] = queue.Queue()
        self.worker: threading.Thread | None = None

        self.status_var = tk.StringVar(value="Ready")
        self.puzzle_var = tk.StringVar()
        self.solver_var = tk.StringVar(value="all")
        self.preview_var = tk.StringVar(value="")
        self.time_var = tk.StringVar(value="30.0")
        self.population_var = tk.StringVar(value="80")
        self.generations_var = tk.StringVar(value="400")
        self.seed_var = tk.StringVar(value="")

        self.build_ui()
        skipped = self.scan_data_directory()
        self.refresh_combobox()
        if self.entries:
            self.select_index(0)
        elif skipped:
            self.status_var.set(f"No puzzles loaded ({skipped} unreadable file(s) in data/).")
        else:
            self.status_var.set("No puzzles found in data/. Use Browse JSON... or Custom Puzzle...")

    def build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.columnconfigure(1, weight=0)
        self.root.rowconfigure(0, weight=1)

        left = ttk.Frame(self.root, padding=(10, 10, 5, 10))
        left.grid(row=0, column=0, sticky="nsew")
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            left,
            width=560,
            height=560,
            bg=COLOR_CANVAS_BG,
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", self.on_canvas_configure)

        self.status_label = ttk.Label(
            left, textvariable=self.status_var, anchor="w", relief=tk.SUNKEN, padding=(6, 3)
        )
        self.status_label.grid(row=1, column=0, sticky="ew", pady=(8, 0))

        right = ttk.Frame(self.root, padding=(5, 10, 10, 10), width=390)
        right.grid(row=0, column=1, sticky="ns")
        right.grid_propagate(False)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(5, weight=1)

        puzzle_frame = ttk.LabelFrame(right, text="Puzzle", padding=8)
        puzzle_frame.grid(row=0, column=0, sticky="ew")
        puzzle_frame.columnconfigure(0, weight=1)
        puzzle_frame.columnconfigure(1, weight=1)
        self.puzzle_combo = ttk.Combobox(
            puzzle_frame, textvariable=self.puzzle_var, state="readonly"
        )
        self.puzzle_combo.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.puzzle_combo.bind("<<ComboboxSelected>>", self.on_combo_selected)
        self.browse_button = ttk.Button(
            puzzle_frame, text="Browse JSON...", command=self.browse_json
        )
        self.browse_button.grid(row=1, column=0, sticky="ew", pady=(6, 0), padx=(0, 3))
        self.custom_button = ttk.Button(
            puzzle_frame, text="Custom Puzzle...", command=self.open_custom_dialog
        )
        self.custom_button.grid(row=1, column=1, sticky="ew", pady=(6, 0), padx=(3, 0))

        solver_frame = ttk.LabelFrame(right, text="Algorithm", padding=8)
        solver_frame.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        solver_frame.columnconfigure(0, weight=1)
        solver_frame.columnconfigure(1, weight=1)
        options = [
            ("Backtracking Search", "backtracking"),
            ("Genetic Algorithm (GA)", "genetic"),
            ("Memetic Algorithm (MA)", "memetic"),
            ("Compare All 3", "all"),
        ]
        for index, (text, value) in enumerate(options):
            ttk.Radiobutton(
                solver_frame, text=text, value=value, variable=self.solver_var
            ).grid(row=index, column=0, columnspan=2, sticky="w", pady=1)

        param_frame = ttk.LabelFrame(right, text="Parameters", padding=8)
        param_frame.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        param_frame.columnconfigure(1, weight=1)
        param_frame.columnconfigure(3, weight=1)
        fields = [
            ("Time Limit (s):", self.time_var),
            ("Population Size:", self.population_var),
            ("Max Generations:", self.generations_var),
            ("Seed (optional):", self.seed_var),
        ]
        for index, (text, var) in enumerate(fields):
            row = index // 2
            col = (index % 2) * 2
            ttk.Label(param_frame, text=text).grid(
                row=row, column=col, sticky="w", padx=(0, 4), pady=2
            )
            ttk.Entry(param_frame, textvariable=var, width=8).grid(
                row=row, column=col + 1, sticky="ew", padx=(0, 8), pady=2
            )

        action_frame = ttk.Frame(right)
        action_frame.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        action_frame.columnconfigure(0, weight=1)
        action_frame.columnconfigure(1, weight=1)
        self.solve_button = ttk.Button(action_frame, text="Solve", command=self.on_solve)
        self.solve_button.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.reset_button = ttk.Button(
            action_frame, text="Reset Board", command=self.on_reset
        )
        self.reset_button.grid(row=0, column=1, sticky="ew", padx=(3, 0))

        preview_frame = ttk.LabelFrame(right, text="Board preview", padding=6)
        preview_frame.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        self.preview_buttons: dict[str, ttk.Radiobutton] = {}
        for index, key in enumerate(SOLVER_ORDER):
            button = ttk.Radiobutton(
                preview_frame,
                text=SHORT_LABELS[key],
                value=key,
                variable=self.preview_var,
                command=self.on_preview_change,
                state=tk.DISABLED,
            )
            button.grid(row=0, column=index, padx=(0, 14))
            self.preview_buttons[key] = button

        result_frame = ttk.LabelFrame(right, text="Results", padding=6)
        result_frame.grid(row=5, column=0, sticky="nsew", pady=(8, 0))
        result_frame.columnconfigure(0, weight=1)
        result_frame.rowconfigure(0, weight=1)
        self.metrics_text = tk.Text(
            result_frame,
            height=8,
            width=40,
            wrap=tk.NONE,
            font="TkFixedFont",
            state=tk.DISABLED,
            relief=tk.FLAT,
            background="#F8FAFC",
        )
        self.metrics_text.grid(row=0, column=0, sticky="nsew")
        y_scroll = ttk.Scrollbar(
            result_frame, orient=tk.VERTICAL, command=self.metrics_text.yview
        )
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll = ttk.Scrollbar(
            result_frame, orient=tk.HORIZONTAL, command=self.metrics_text.xview
        )
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.metrics_text.configure(
            yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set
        )

    def scan_data_directory(self) -> int:
        data_dir = Path(__file__).resolve().parents[2] / "data"
        if not data_dir.is_dir():
            return 0
        skipped = 0
        for path in sorted(data_dir.glob("*.json"), key=lambda p: p.name.lower()):
            try:
                puzzles = list(load_puzzles_from_json(path))
            except (ValueError, OSError, KeyError, TypeError):
                skipped += 1
                continue
            for puzzle in puzzles:
                self.entries.append((puzzle_label(path.name, puzzle), puzzle))
        return skipped

    def refresh_combobox(self) -> None:
        self.puzzle_combo["values"] = [label for label, _ in self.entries]

    def select_index(self, index: int) -> None:
        if not 0 <= index < len(self.entries):
            return
        label, puzzle = self.entries[index]
        self.puzzle_combo.current(index)
        self.puzzle = puzzle
        self.clear_results()
        self.draw_board()
        self.status_var.set(f"Loaded {label}")

    def on_combo_selected(self, _event: tk.Event) -> None:
        if self.running:
            return
        self.select_index(self.puzzle_combo.current())

    def browse_json(self) -> None:
        path = filedialog.askopenfilename(
            title="Open puzzle JSON", filetypes=JSON_FILE_TYPES
        )
        if not path:
            return
        file_path = Path(path)
        try:
            puzzles = list(load_puzzles_from_json(file_path))
        except (ValueError, OSError, KeyError, TypeError) as exc:
            messagebox.showerror("Could not load file", f"{file_path.name}: {exc}")
            return
        if not puzzles:
            messagebox.showerror(
                "Could not load file", f"{file_path.name} contains no puzzles."
            )
            return
        first_index = len(self.entries)
        for puzzle in puzzles:
            self.entries.append((puzzle_label(file_path.name, puzzle), puzzle))
        self.refresh_combobox()
        self.select_index(first_index)

    def open_custom_dialog(self) -> None:
        if self.running:
            return
        CustomPuzzleDialog(self.root, self.add_custom_puzzle)

    def add_custom_puzzle(self, puzzle: NurikabePuzzle) -> None:
        self.entries.append((puzzle_label("custom", puzzle), puzzle))
        self.refresh_combobox()
        self.select_index(len(self.entries) - 1)

    def clear_results(self) -> None:
        self.results = {}
        self.board = None
        self.preview_var.set("")
        for button in self.preview_buttons.values():
            button.configure(state=tk.DISABLED)
        self.set_metrics("")

    def on_reset(self) -> None:
        if self.running:
            return
        self.clear_results()
        self.draw_board()
        self.status_var.set("Board reset.")

    def current_board(self) -> np.ndarray | None:
        if self.board is None or self.puzzle is None:
            return None
        board = np.asarray(self.board)
        if board.shape != (self.puzzle.rows, self.puzzle.cols):
            return None
        return board

    def on_canvas_configure(self, _event: tk.Event) -> None:
        self.draw_board()

    def draw_board(self) -> None:
        canvas = self.canvas
        canvas.delete("all")
        width = max(canvas.winfo_width(), 1)
        height = max(canvas.winfo_height(), 1)
        puzzle = self.puzzle
        if puzzle is None:
            canvas.create_text(
                width / 2,
                height / 2,
                text="No puzzle loaded",
                fill=COLOR_HINT,
                font=("TkDefaultFont", 14),
            )
            return

        rows, cols = puzzle.rows, puzzle.cols
        cell = min(
            (width - 2 * CANVAS_MARGIN) // cols,
            (height - 2 * CANVAS_MARGIN) // rows,
        )
        cell = max(cell, MIN_CELL_SIZE)
        total_w = cell * cols
        total_h = cell * rows
        x0 = (width - total_w) // 2
        y0 = (height - total_h) // 2
        board = self.current_board()
        font = ("TkDefaultFont", max(8, int(cell * 0.45)), "bold")

        for r in range(rows):
            for c in range(cols):
                x = x0 + c * cell
                y = y0 + r * cell
                is_clue = puzzle.is_clue_cell(r, c)
                if is_clue:
                    fill = COLOR_WHITE
                else:
                    value = UNKNOWN if board is None else int(board[r, c])
                    fill = cell_fill(value)
                canvas.create_rectangle(
                    x, y, x + cell, y + cell, fill=fill, outline=COLOR_BORDER
                )
                if is_clue:
                    clue = clue_value(puzzle, r, c)
                    if clue is not None:
                        canvas.create_text(
                            x + cell / 2,
                            y + cell / 2,
                            text=str(clue),
                            fill=COLOR_CLUE_TEXT,
                            font=font,
                        )

        canvas.create_rectangle(
            x0, y0, x0 + total_w, y0 + total_h, outline=COLOR_FRAME, width=2
        )

    def set_metrics(self, text: str) -> None:
        self.metrics_text.configure(state=tk.NORMAL)
        self.metrics_text.delete("1.0", tk.END)
        self.metrics_text.insert(tk.END, text)
        self.metrics_text.configure(state=tk.DISABLED)
        self.metrics_text.see("1.0")

    def read_parameters(self) -> Params | None:
        try:
            time_limit = float(self.time_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid parameter", "Time Limit must be a number.")
            return None
        if time_limit <= 0:
            messagebox.showerror("Invalid parameter", "Time Limit must be greater than 0.")
            return None

        population_text = self.population_var.get().strip()
        if not population_text.isdigit() or int(population_text) < 3:
            messagebox.showerror(
                "Invalid parameter", "Population Size must be a whole number of at least 3."
            )
            return None

        generations_text = self.generations_var.get().strip()
        if not generations_text.isdigit() or int(generations_text) < 1:
            messagebox.showerror(
                "Invalid parameter", "Max Generations must be a whole number of at least 1."
            )
            return None

        seed_text = self.seed_var.get().strip()
        seed: int | None = None
        if seed_text:
            try:
                seed = int(seed_text)
            except ValueError:
                messagebox.showerror(
                    "Invalid parameter", "Seed must be a whole number or left empty."
                )
                return None

        return time_limit, int(population_text), int(generations_text), seed

    def set_running(self, running: bool) -> None:
        self.running = running
        state = tk.DISABLED if running else tk.NORMAL
        self.solve_button.configure(state=state)
        self.reset_button.configure(state=state)
        self.browse_button.configure(state=state)
        self.custom_button.configure(state=state)
        self.puzzle_combo.configure(state="disabled" if running else "readonly")

    def on_solve(self) -> None:
        if self.running:
            return
        if self.puzzle is None:
            messagebox.showerror("No puzzle", "Load or create a puzzle first.")
            return
        params = self.read_parameters()
        if params is None:
            return

        choice = self.solver_var.get()
        keys = SOLVER_ORDER if choice == "all" else (choice,)
        self.clear_results()
        self.draw_board()
        self.set_running(True)
        self.status_var.set("Solving...")

        self.worker = threading.Thread(
            target=self.run_worker,
            args=(self.puzzle, keys, params),
            daemon=True,
        )
        self.worker.start()
        self.root.after(POLL_INTERVAL_MS, self.poll_queue)

    def run_worker(
        self,
        puzzle: NurikabePuzzle,
        keys: tuple[str, ...],
        params: Params,
    ) -> None:
        time_limit, population, generations, seed = params
        try:
            results: dict[str, SolverResult] = {}
            for key in keys:
                solver = build_solver(key, time_limit, population, generations, seed)
                results[key] = solver.solve(puzzle)
            self.result_queue.put(("done", results))
        except Exception as exc:
            self.result_queue.put(("error", f"{type(exc).__name__}: {exc}"))

    def poll_queue(self) -> None:
        try:
            kind, payload = self.result_queue.get_nowait()
        except queue.Empty:
            self.root.after(POLL_INTERVAL_MS, self.poll_queue)
            return

        self.set_running(False)
        if kind == "error" and isinstance(payload, str):
            self.status_var.set("Solver failed.")
            self.set_metrics(f"Error\n{payload}")
            messagebox.showerror("Solver error", payload)
            return
        if isinstance(payload, dict):
            self.show_results(payload)

    def choose_preview_key(self, results: dict[str, SolverResult]) -> str:
        for key in PREVIEW_PRIORITY:
            result = results.get(key)
            if result is not None and result.solved and result.board is not None:
                return key
        for key in PREVIEW_PRIORITY:
            result = results.get(key)
            if result is not None and result.board is not None:
                return key
        return next(iter(results))

    def show_results(self, results: dict[str, SolverResult]) -> None:
        self.results = results
        for key, button in self.preview_buttons.items():
            button.configure(state=tk.NORMAL if key in results else tk.DISABLED)
        key = self.choose_preview_key(results)
        self.preview_var.set(key)
        self.board = results[key].board
        self.draw_board()
        self.set_metrics(self.format_metrics(results))
        summary = ", ".join(
            f"{SHORT_LABELS[k]}: {status_text(r)}" for k, r in results.items()
        )
        self.status_var.set(f"Finished - {summary}")

    def on_preview_change(self) -> None:
        key = self.preview_var.get()
        result = self.results.get(key)
        if result is None:
            return
        self.board = result.board
        self.draw_board()
        if result.board is None:
            self.status_var.set(f"{SOLVER_LABELS[key]} returned no board.")
        else:
            self.status_var.set(f"Showing {SOLVER_LABELS[key]} board.")

    def verification_text(self, result: SolverResult) -> str:
        if result.board is None or self.puzzle is None:
            return "N/A"
        return "YES" if is_valid_solution(self.puzzle, result.board) else "NO"

    def format_metrics(self, results: dict[str, SolverResult]) -> str:
        lines: list[str] = []
        for key, result in results.items():
            lines.append(SOLVER_LABELS[key])
            lines.append(f"  Status         : {status_text(result)}")
            lines.append(f"  Verified valid : {self.verification_text(result)}")
            lines.append(f"  Elapsed (s)    : {result.elapsed_time:.4f}")
            if isinstance(result, BacktrackingResult):
                lines.append(f"  Nodes explored : {result.nodes_explored}")
                lines.append(f"  Pruned branches: {result.pruned_branches}")
                if result.board is None:
                    lines.append("  Board          : none returned")
            else:
                lines.append(f"  Generations    : {result.generations_run}")
                lines.append(f"  Best penalty   : {result.best_penalty:.4f}")
                lines.append(f"  Best fitness   : {result.best_fitness:.4f}")
                lines.append(f"  Stopped reason : {result.stopped_reason}")
            lines.append("")

        if len(results) > 1:
            lines.append("Comparison")
            lines.append(f"{'Solver':<8}{'Solved':<8}{'Valid':<7}{'Time (s)':<10}")
            for key, result in results.items():
                solved = "Yes" if result.solved else "No"
                lines.append(
                    f"{SHORT_LABELS[key]:<8}{solved:<8}"
                    f"{self.verification_text(result):<7}{result.elapsed_time:<10.4f}"
                )
        return "\n".join(lines).rstrip()


def launch_app() -> None:
    root = tk.Tk()
    NurikabeApp(root)
    root.mainloop()


if __name__ == "__main__":
    launch_app()
