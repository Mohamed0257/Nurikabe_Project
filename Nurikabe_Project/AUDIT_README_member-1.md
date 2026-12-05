# Nurikabe – Clean Working Copy (Member 1 files)

This is a clean-named working copy of the files supplied in the original ZIP. The original ZIP was not modified.

## Included
- `core.py` – puzzle definitions, parser, grid helpers, validator, violation counter.
- `main.py` – CLI/GUI launcher and algorithm selection.
- `gui.py` – Tkinter interface.
- `test_core.py` – unit tests for the core module.
- `puzzles/sample_5x5.txt`
- `puzzles/assignment_9x10.txt`

## Audit results
- Python syntax compilation: passed for all four Python files.
- Core unit tests: 69 passed, 0 failed.
- `main.py --help`: runs and displays CLI options.
- Puzzle parser: both supplied text puzzles parse successfully.
- Built-in puzzles: 5x5, 6x6, 7x7, and 9x10 definitions exist in `core.py`.

## Important integration contract
`parse_puzzle(filepath)` returns `(clues, rows, cols)`.
Grid encoding: `LAND = 0`, `WATER = 1`, `EMPTY = -1`.
The solver interface specified by the team document is `solve(clues, rows, cols, **params)`.

## Not included yet
`backtracking.py`, `ga.py`, and `ma.py` were not present in the supplied ZIP. Therefore, full solver execution and comparative experiments cannot be run yet.

## Run tests
From this folder:
```bash
python -m unittest -v test_core
```

## Run CLI help
```bash
python main.py --help
```
