
import sys
import csv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core import PUZZLES, is_valid, count_violations


def load_dataset():
    dataset = []

    for name, puzzle in PUZZLES.items():
        rows = puzzle["rows"]
        cols = puzzle["cols"]
        clues = puzzle["clues"]

        total_cells = rows * cols
        land_cells = sum(clues.values())
        water_cells = total_cells - land_cells

        dataset.append({
            "name": name,
            "rows": rows,
            "cols": cols,
            "clues": clues,
            "clue_count": len(clues),
            "total_cells": total_cells,
            "land_cells": land_cells,
            "water_cells": water_cells
        })

    return dataset


def evaluate_solution(grid, clues):
    violations = count_violations(grid, clues)

    return {
        "success": is_valid(grid, clues),
        "total_violations": violations["total_violations"],
        "violations": violations
    }


def print_dataset(dataset):
    print("\nNURIKABE EXPERIMENT DATASET")
    print("=" * 50)

    for puzzle in dataset:
        print(f"\nPuzzle: {puzzle['name']}")
        print(f"Grid size: {puzzle['rows']} x {puzzle['cols']}")
        print(f"Total cells: {puzzle['total_cells']}")
        print(f"Number of clues: {puzzle['clue_count']}")
        print(f"Land cells: {puzzle['land_cells']}")
        print(f"Water cells: {puzzle['water_cells']}")

    print("\n" + "=" * 50)
    print(f"Total puzzles: {len(dataset)}")


def save_dataset_csv(dataset):
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(exist_ok=True)

    output_file = results_dir / "dataset_summary.csv"

    fields = [
        "name",
        "rows",
        "cols",
        "clue_count",
        "total_cells",
        "land_cells",
        "water_cells"
    ]

    with open(output_file, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for puzzle in dataset:
            writer.writerow({
                field: puzzle[field]
                for field in fields
            })

    print("\nDataset saved to:", output_file)

def save_algorithm_result(result):
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(exist_ok=True)

    output_file = results_dir / "algorithm_results.csv"

    fields = [
        "puzzle",
        "algorithm",
        "success",
        "runtime_seconds",
        "nodes_expanded",
        "generations",
        "best_fitness",
        "total_violations"
    ]

    file_exists = output_file.exists() and output_file.stat().st_size > 0

    with open(output_file, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)

        if not file_exists:
            writer.writeheader()

        writer.writerow({
            field: result.get(field, "")
            for field in fields
        })
if __name__ == "__main__":
    dataset = load_dataset()
    print_dataset(dataset)
    save_dataset_csv(dataset)
