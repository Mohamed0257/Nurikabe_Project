from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import numpy as np

from src.constraints import BoardEvaluation, evaluate_board
from src.puzzle import BLACK, WHITE, NurikabePuzzle


SELECTION_METHODS: frozenset[str] = frozenset({"tournament", "roulette", "ranking"})
CROSSOVER_METHODS: frozenset[str] = frozenset({"uniform", "single_point", "two_point", "multi_point"})
MUTATION_METHODS: frozenset[str] = frozenset({"bit_flip", "swap", "inversion"})
SURVIVOR_METHODS: frozenset[str] = frozenset({"elitist", "replace_population", "replace_worst"})
CUT_POINTS: dict[str, int] = {"single_point": 1, "two_point": 2, "multi_point": 3}


@dataclass
class EvolutionaryResult:
    solved: bool
    board: np.ndarray | None
    best_penalty: float
    best_fitness: float
    generations_run: int
    elapsed_time: float
    penalty_history: list[float]
    stopped_reason: str


class GeneticSolver:
    def __init__(
        self,
        population_size: int = 80,
        max_generations: int = 400,
        crossover_rate: float = 0.85,
        mutation_rate: float = 0.05,
        tournament_size: int = 3,
        elitism_count: int = 2,
        stagnation_limit: int | None = 100,
        time_limit: float | None = 30.0,
        seed: int | None = None,
        selection_method: str = "tournament",
        crossover_method: str = "uniform",
        mutation_method: str = "bit_flip",
        survivor_method: str = "elitist",
    ) -> None:
        if population_size < 2:
            raise ValueError(f"population_size must be at least 2 (got {population_size}).")
        if max_generations < 1:
            raise ValueError(f"max_generations must be at least 1 (got {max_generations}).")
        if not 0.0 <= crossover_rate <= 1.0:
            raise ValueError(f"crossover_rate must be in [0.0, 1.0] (got {crossover_rate}).")
        if not 0.0 <= mutation_rate <= 1.0:
            raise ValueError(f"mutation_rate must be in [0.0, 1.0] (got {mutation_rate}).")
        if tournament_size < 1:
            raise ValueError(f"tournament_size must be at least 1 (got {tournament_size}).")
        if elitism_count < 0 or elitism_count >= population_size:
            raise ValueError(
                f"elitism_count must be in [0, population_size) (got {elitism_count})."
            )
        if stagnation_limit is not None and stagnation_limit <= 0:
            raise ValueError(f"stagnation_limit must be positive (got {stagnation_limit}).")
        if time_limit is not None and time_limit <= 0:
            raise ValueError(f"time_limit must be positive (got {time_limit}).")
        if selection_method not in SELECTION_METHODS:
            raise ValueError(
                f"selection_method must be one of {sorted(SELECTION_METHODS)} (got {selection_method!r})."
            )
        if crossover_method not in CROSSOVER_METHODS:
            raise ValueError(
                f"crossover_method must be one of {sorted(CROSSOVER_METHODS)} (got {crossover_method!r})."
            )
        if mutation_method not in MUTATION_METHODS:
            raise ValueError(
                f"mutation_method must be one of {sorted(MUTATION_METHODS)} (got {mutation_method!r})."
            )
        if survivor_method not in SURVIVOR_METHODS:
            raise ValueError(
                f"survivor_method must be one of {sorted(SURVIVOR_METHODS)} (got {survivor_method!r})."
            )

        self.population_size: int = population_size
        self.max_generations: int = max_generations
        self.crossover_rate: float = crossover_rate
        self.mutation_rate: float = mutation_rate
        self.tournament_size: int = tournament_size
        self.elitism_count: int = elitism_count
        self.stagnation_limit: int | None = stagnation_limit
        self.time_limit: float | None = time_limit
        self.seed: int | None = seed
        self.selection_method: str = selection_method
        self.crossover_method: str = crossover_method
        self.mutation_method: str = mutation_method
        self.survivor_method: str = survivor_method

    @staticmethod
    def compute_penalty(puzzle: NurikabePuzzle, evaluation: BoardEvaluation) -> float:
        if evaluation.is_valid:
            return 0.0

        penalty = 10.0 * evaluation.pool_2x2_count
        if puzzle.total_water_cells > 0 and evaluation.water_components_count == 0:
            penalty += 20.0
        elif evaluation.water_components_count > 1:
            penalty += (
                5.0 * (evaluation.water_components_count - 1)
                + 3.0 * evaluation.disconnected_water_cells
            )
        penalty += 6.0 * evaluation.island_size_error
        penalty += 12.0 * evaluation.merged_clue_violations
        penalty += 8.0 * evaluation.unnumbered_island_count + 4.0 * evaluation.unnumbered_white_cells
        penalty += 50.0 * evaluation.wrong_clue_cells
        penalty += 2.0 * evaluation.white_count_diff

        return penalty if penalty > 0.0 else 1.0

    def evaluate_chromosome(
        self, puzzle: NurikabePuzzle, chromosome: np.ndarray
    ) -> tuple[float, BoardEvaluation]:
        board = puzzle.decode_chromosome(chromosome)
        evaluation = evaluate_board(puzzle, board)
        return self.compute_penalty(puzzle, evaluation), evaluation

    @staticmethod
    def fitness_from_penalty(penalty: float) -> float:
        return 1.0 / (1.0 + penalty)

    def _refine_chromosome(
        self, puzzle: NurikabePuzzle, chromosome: np.ndarray, rng: np.random.Generator
    ) -> np.ndarray:
        return chromosome

    def _initialize_population(
        self, puzzle: NurikabePuzzle, rng: np.random.Generator
    ) -> list[np.ndarray]:
        length = len(puzzle.unknown_positions)
        p_black = puzzle.total_water_cells / max(1, length)
        p_black = min(0.85, max(0.15, p_black))
        return [
            (rng.random(length) < p_black).astype(np.int8)
            for _ in range(self.population_size)
        ]

    def _tournament_select(
        self,
        population: list[np.ndarray],
        penalties: list[float],
        rng: np.random.Generator,
    ) -> np.ndarray:
        size = min(self.tournament_size, len(population))
        indices = rng.choice(len(population), size=size, replace=False)
        winner = min((int(i) for i in indices), key=lambda i: penalties[i])
        return population[winner].copy()

    def _roulette_select(
        self,
        population: list[np.ndarray],
        penalties: list[float],
        rng: np.random.Generator,
    ) -> np.ndarray:
        weights = np.array([1.0 / (1.0 + penalty) for penalty in penalties], dtype=np.float64)
        probs = weights / weights.sum()
        idx = int(rng.choice(len(population), p=probs))
        return population[idx].copy()

    def _ranking_select(
        self,
        population: list[np.ndarray],
        penalties: list[float],
        rng: np.random.Generator,
    ) -> np.ndarray:
        worst_to_best = np.argsort(-np.asarray(penalties, dtype=np.float64), kind="stable")
        ranks = np.empty(len(population), dtype=np.float64)
        ranks[worst_to_best] = np.arange(1, len(population) + 1, dtype=np.float64)
        probs = ranks / ranks.sum()
        idx = int(rng.choice(len(population), p=probs))
        return population[idx].copy()

    def _select_parent(
        self,
        population: list[np.ndarray],
        penalties: list[float],
        rng: np.random.Generator,
    ) -> np.ndarray:
        if self.selection_method == "roulette":
            return self._roulette_select(population, penalties, rng)
        if self.selection_method == "ranking":
            return self._ranking_select(population, penalties, rng)
        return self._tournament_select(population, penalties, rng)

    def _uniform_crossover(
        self, parent1: np.ndarray, parent2: np.ndarray, rng: np.random.Generator
    ) -> tuple[np.ndarray, np.ndarray]:
        if rng.random() < self.crossover_rate:
            mask = rng.random(parent1.shape[0]) < 0.5
            child1 = np.where(mask, parent1, parent2).astype(np.int8)
            child2 = np.where(mask, parent2, parent1).astype(np.int8)
            return child1, child2
        return parent1.copy(), parent2.copy()

    def _point_crossover(
        self,
        parent1: np.ndarray,
        parent2: np.ndarray,
        rng: np.random.Generator,
        points: int,
    ) -> tuple[np.ndarray, np.ndarray]:
        length = parent1.shape[0]
        if rng.random() >= self.crossover_rate or length < 2:
            return parent1.copy(), parent2.copy()

        points = min(points, length - 1)
        if points == 1:
            cuts = [int(rng.integers(1, length))]
        else:
            cuts = sorted(int(c) for c in rng.choice(range(1, length), size=points, replace=False))

        bounds = [0, *cuts, length]
        child1 = parent1.copy()
        child2 = parent2.copy()
        for segment in range(1, len(bounds) - 1, 2):
            lo, hi = bounds[segment], bounds[segment + 1]
            child1[lo:hi] = parent2[lo:hi]
            child2[lo:hi] = parent1[lo:hi]
        return child1.astype(np.int8), child2.astype(np.int8)

    def _crossover(
        self, parent1: np.ndarray, parent2: np.ndarray, rng: np.random.Generator
    ) -> tuple[np.ndarray, np.ndarray]:
        points = CUT_POINTS.get(self.crossover_method)
        if points is None:
            return self._uniform_crossover(parent1, parent2, rng)
        return self._point_crossover(parent1, parent2, rng, points)

    def _mutate(self, chromosome: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        if self.mutation_method == "swap":
            return self._swap_mutation(chromosome, rng)
        if self.mutation_method == "inversion":
            return self._inversion_mutation(chromosome, rng)
        mask = rng.random(chromosome.shape[0]) < self.mutation_rate
        return np.where(mask, BLACK - chromosome, chromosome).astype(np.int8)

    def _swap_mutation(self, chromosome: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        mutated = chromosome.copy()
        length = mutated.shape[0]
        if length >= 2 and self.mutation_rate > 0.0:
            num_swaps = max(1, int(round(length * self.mutation_rate / 2)))
            for _ in range(num_swaps):
                i, j = (int(v) for v in rng.choice(length, size=2, replace=False))
                mutated[i], mutated[j] = mutated[j], mutated[i]
        return mutated.astype(np.int8)

    def _inversion_mutation(self, chromosome: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        mutated = chromosome.copy()
        length = mutated.shape[0]
        if length >= 2 and rng.random() < self.mutation_rate:
            i, j = sorted(int(v) for v in rng.choice(length, size=2, replace=False))
            mutated[i : j + 1] = mutated[i : j + 1][::-1]
        return mutated.astype(np.int8)

    def solve(self, puzzle: NurikabePuzzle) -> EvolutionaryResult:
        start = time.perf_counter()
        deadline = None if self.time_limit is None else start + self.time_limit
        rng = np.random.default_rng(self.seed)

        def expired() -> bool:
            return deadline is not None and time.perf_counter() > deadline

        length = len(puzzle.unknown_positions)
        if length == 0:
            empty = np.zeros(0, dtype=np.int8)
            penalty, _ = self.evaluate_chromosome(puzzle, empty)
            return EvolutionaryResult(
                solved=penalty == 0.0,
                board=puzzle.decode_chromosome(empty),
                best_penalty=penalty,
                best_fitness=self.fitness_from_penalty(penalty),
                generations_run=0,
                elapsed_time=time.perf_counter() - start,
                penalty_history=[penalty],
                stopped_reason="solved" if penalty == 0.0 else "no_free_cells",
            )

        population = [
            self._refine_chromosome(puzzle, individual, rng).astype(np.int8)
            for individual in self._initialize_population(puzzle, rng)
        ]
        penalties = [self.evaluate_chromosome(puzzle, ind)[0] for ind in population]

        best_index = int(np.argmin(penalties))
        best_chromosome = population[best_index].copy()
        best_penalty = penalties[best_index]
        penalty_history: list[float] = [best_penalty]
        generations_run = 0
        stagnation_count = 0
        stopped_reason = "max_generations"

        if best_penalty == 0.0:
            stopped_reason = "solved"
        else:
            for generation in range(1, self.max_generations + 1):
                if expired():
                    stopped_reason = "time_limit"
                    break

                if self.survivor_method == "elitist":
                    elite_count = self.elitism_count
                else:
                    elite_count = 0

                order = np.argsort(penalties, kind="stable")
                elite_indices = [int(i) for i in order[:elite_count]]
                new_population = [population[i].copy() for i in elite_indices]
                new_penalties = [penalties[i] for i in elite_indices]

                interrupted = False
                offspring: list[np.ndarray] = []
                needed = self.population_size - len(new_population)
                while len(offspring) < needed:
                    if expired():
                        interrupted = True
                        break
                    parent1 = self._select_parent(population, penalties, rng)
                    parent2 = self._select_parent(population, penalties, rng)
                    child1, child2 = self._crossover(parent1, parent2, rng)
                    for child in (child1, child2):
                        if len(offspring) >= needed:
                            break
                        mutated = self._mutate(child, rng)
                        offspring.append(
                            self._refine_chromosome(puzzle, mutated, rng).astype(np.int8)
                        )

                if interrupted:
                    stopped_reason = "time_limit"
                    break

                offspring_penalties = [self.evaluate_chromosome(puzzle, child)[0] for child in offspring]

                if self.survivor_method == "replace_worst":
                    combined = population + offspring
                    combined_penalties = penalties + offspring_penalties
                    keep = np.argsort(combined_penalties, kind="stable")[: self.population_size]
                    population = [combined[int(i)] for i in keep]
                    penalties = [combined_penalties[int(i)] for i in keep]
                else:
                    population = new_population + offspring
                    penalties = new_penalties + offspring_penalties
                generations_run = generation

                generation_best = int(np.argmin(penalties))
                if penalties[generation_best] < best_penalty:
                    best_penalty = penalties[generation_best]
                    best_chromosome = population[generation_best].copy()
                    stagnation_count = 0
                else:
                    stagnation_count += 1
                penalty_history.append(best_penalty)

                if best_penalty == 0.0:
                    stopped_reason = "solved"
                    break
                if expired():
                    stopped_reason = "time_limit"
                    break
                if self.stagnation_limit is not None and stagnation_count >= self.stagnation_limit:
                    stopped_reason = "stagnation"
                    break

        best_board = puzzle.decode_chromosome(best_chromosome)
        return EvolutionaryResult(
            solved=best_penalty == 0.0,
            board=best_board,
            best_penalty=best_penalty,
            best_fitness=self.fitness_from_penalty(best_penalty),
            generations_run=generations_run,
            elapsed_time=time.perf_counter() - start,
            penalty_history=penalty_history,
            stopped_reason=stopped_reason,
        )


def solve_genetic(puzzle: NurikabePuzzle, **kwargs: Any) -> EvolutionaryResult:
    solver = GeneticSolver(**kwargs)
    return solver.solve(puzzle)
