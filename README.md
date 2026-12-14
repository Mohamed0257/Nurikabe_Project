# Nurikabe AI Solver

A Python implementation of the Nurikabe puzzle with three solving approaches:

- Backtracking search
- Genetic Algorithm (GA)
- Memetic Algorithm (MA)

The project includes an interactive desktop GUI, a command-line interface, built-in benchmark puzzles, solver experiments, and automated tests.

## Features

- Solve puzzles with Backtracking, Genetic Algorithm, or Memetic Algorithm.
- Run all three solvers and compare their results.
- Load built-in JSON puzzles or enter a custom puzzle through the GUI or CLI.
- Verify returned boards against Nurikabe rules.
- Track execution time, explored nodes, generations, penalties, and stopping reasons.
- Generate benchmark CSV files and convergence plots.

## Requirements

- Python 3.10 or newer
- NumPy
- Matplotlib
- Tkinter (normally included with standard Python installations on Windows)

Install the Python packages:

```powershell
python -m pip install numpy matplotlib
```

## Installation

```powershell
git clone https://github.com/Mohamed0257/Nurikabe_Project.git
cd Nurikabe_Project
git switch dev
python -m pip install numpy matplotlib
```

## Run the GUI

```powershell
python main.py
```

The GUI supports:

- Selecting puzzles from `data/`
- Entering custom puzzles
- Loading a puzzle JSON file
- Running one solver or comparing all solvers
- Viewing the result board and solver metrics

## Run the CLI

Interactive mode:

```powershell
python cli.py
```

Solve a specific puzzle directly:

```powershell
python cli.py --file data/5x5_easy.json --id easy_5x5_01 --solver all
```

Available solver options:

```text
backtracking
genetic
memetic
all
```

CLI parameters:

```text
--file         Path to a puzzle JSON file
--id           Puzzle ID inside the JSON file
--solver       Backtracking, GA, MA, or all
--time-limit   Maximum solving time in seconds
--population   Population size for GA/MA
--generations  Maximum generations for GA/MA
--seed         Random seed for reproducible GA/MA runs
```

Examples:

```powershell
python cli.py --file data/7x7_medium.json --id medium_7x7_01 --solver backtracking --time-limit 30

python cli.py --file data/10x10_hard.json --id hard_10x10_01 --solver genetic --seed 42

python cli.py --file data/5x5_easy.json --id easy_5x5_01 --solver memetic --population 80 --generations 400 --seed 42
```

## Project Structure

```text
Nurikabe_Project/
|-- main.py                  # Desktop GUI entry point
|-- cli.py                   # Command-line interface
|-- data/                    # Easy, medium, and hard benchmark puzzles
|-- src/
|   |-- puzzle.py            # Puzzle model and JSON loading
|   |-- constraints.py       # Nurikabe rules and board validation
|   |-- gui/app.py           # Tkinter GUI
|   |-- solvers/
|   |   |-- backtracking.py  # Backtracking solver
|   |   |-- genetic.py       # Genetic Algorithm
|   |   `-- memetic.py       # Memetic Algorithm
|   `-- experiments/
|       |-- runner.py        # Benchmark and ablation runner
|       `-- plotter.py       # Benchmark plot generation
|-- tests/                   # Unit tests
|-- results/                 # Generated benchmark reports and plots
`-- context/                 # Read-only reference files
```

## Puzzle JSON Format

```json
{
  "dataset_name": "Example dataset",
  "difficulty": "easy",
  "puzzles": [
    {
      "id": "example_5x5",
      "name": "Example Puzzle",
      "rows": 5,
      "cols": 5,
      "grid": [
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0]
      ]
    }
  ]
}
```

In a puzzle grid:

- `0` means an unknown or blank cell.
- A positive integer is a clue, representing the number of white cells in that island.

## Solving Algorithms

### Backtracking

Backtracking assigns black and white states to unknown cells in an ordered search and prunes invalid partial boards. It reports explored nodes, pruned branches, elapsed time, and timeout status.

### Genetic Algorithm

The GA uses chromosome encoding, population initialization, parent selection, crossover, mutation, penalty evaluation, elitism, and survivor replacement. It supports tournament, roulette, and ranking selection, as well as several crossover, mutation, and survivor strategies.

### Memetic Algorithm

The MA extends the GA with puzzle-specific repair and local-search refinements:

- Remove 2x2 black pools.
- Repair unnumbered white components.
- Repair undersized or oversized white islands.
- Apply component-based and local board improvements.

## Run Tests

Run the test suite with unittest:

```powershell
python -m unittest discover -s tests -v
```

## Run Benchmarks

Run the benchmark and ablation experiments:

```powershell
python -m src.experiments.runner
```

Generate plots from benchmark results:

```powershell
python -m src.experiments.plotter
```

Generated reports and plots are stored in `results/`.

## Benchmark Puzzles

The repository includes three puzzle datasets:

| Dataset | Size | Puzzles |
|---|---:|---:|
| `5x5_easy.json` | 5x5 | 3 |
| `7x7_medium.json` | 7x7 | 3 |
| `10x10_hard.json` | 10x10 | 3 |