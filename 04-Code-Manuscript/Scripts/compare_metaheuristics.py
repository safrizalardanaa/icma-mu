import argparse
import math
import os
from pathlib import Path
import sys
import time
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bl_iv_portfolio_optimization import build_iv_covariance
from plot_single_stock_pareto import compute_pareto_ranks, generate_random_portfolios

PROJECT_ROOT = SCRIPT_DIR.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


def repair_weights(w: np.ndarray) -> np.ndarray:
    """Proyeksi ke simpleks: w_i >= 0 dan sum(w_i) = 1."""
    w = np.maximum(w, 0.0)
    s = float(np.sum(w))
    if s <= 1e-12:
        return np.full_like(w, 1.0 / len(w))
    return w / s


def sbx_and_mutate(
    p1: np.ndarray,
    p2: np.ndarray,
    rng: np.random.Generator,
    eta_c: float = 15.0,
    eta_m: float = 20.0,
    pm: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Simulated Binary Crossover (SBX) + Polynomial Mutation + simplex repair."""
    n = len(p1)
    if pm is None:
        pm = 1.0 / n

    c1, c2 = p1.copy(), p2.copy()
    if rng.random() < 0.9:
        for i in range(n):
            if rng.random() <= 0.5 and abs(p1[i] - p2[i]) > 1e-12:
                y1, y2 = min(p1[i], p2[i]), max(p1[i], p2[i])
                u = rng.random()
                beta = 1.0 + (2.0 * y1 / (y2 - y1))
                alpha = 2.0 - beta ** (-(eta_c + 1.0))
                if u <= 1.0 / alpha:
                    betaq = (u * alpha) ** (1.0 / (eta_c + 1.0))
                else:
                    betaq = (1.0 / (2.0 - u * alpha)) ** (1.0 / (eta_c + 1.0))
                ch1 = 0.5 * ((y1 + y2) - betaq * (y2 - y1))
                ch2 = 0.5 * ((y1 + y2) + betaq * (y2 - y1))
                c1[i] = np.clip(ch1, 0.0, 1.0)
                c2[i] = np.clip(ch2, 0.0, 1.0)

    for child in (c1, c2):
        for i in range(n):
            if rng.random() < pm:
                y = child[i]
                u = rng.random()
                if u < 0.5:
                    delta = (2.0 * u) ** (1.0 / (eta_m + 1.0)) - 1.0
                else:
                    delta = 1.0 - (2.0 * (1.0 - u)) ** (1.0 / (eta_m + 1.0))
                child[i] = np.clip(y + delta, 0.0, 1.0)

    return repair_weights(c1), repair_weights(c2)


def evaluate_population(
    W: np.ndarray, mu: np.ndarray, Sigma: np.ndarray
) -> np.ndarray:
    """Evaluasi Eq. (12): f1 = -w^T mu, f2 = w^T Sigma w."""
    f1 = -(W @ mu)
    f2 = np.einsum("ij,jk,ik->i", W, Sigma, W)
    return np.column_stack([f1, f2])


def non_dominated_mask(F: np.ndarray) -> np.ndarray:
    """Mengembalikan mask boolean titik-titik non-dominated (minimization)."""
    n = len(F)
    is_nd = np.ones(n, dtype=bool)
    for i in range(n):
        if not is_nd[i]:
            continue
        dominates_i = np.all(F <= F[i], axis=1) & np.any(F < F[i], axis=1)
        if np.any(dominates_i):
            is_nd[i] = False
    return is_nd


def compute_hypervolume_2d(F: np.ndarray, ref_point: np.ndarray) -> float:
    """Menghitung Hypervolume eksak 2D untuk masalah minimasi terhadap ref_point."""
    valid = (F[:, 0] < ref_point[0]) & (F[:, 1] < ref_point[1])
    F_v = F[valid]
    if len(F_v) == 0:
        return 0.0

    nd = non_dominated_mask(F_v)
    front = F_v[nd]
    # Urutkan berdasarkan f1 menaik (f2 akan menurun)
    front = front[np.argsort(front[:, 0])]

    hv = 0.0
    prev_f2 = ref_point[1]
    for f1, f2 in front:
        hv += (ref_point[0] - f1) * (prev_f2 - f2)
        prev_f2 = f2
    return float(hv)


def best_sharpe_ratio(F: np.ndarray, r_f: float) -> float:
    """Menghitung Sharpe Ratio terbaik pada populasi saat ini."""
    rets = -F[:, 0]
    vols = np.sqrt(np.maximum(F[:, 1], 1e-12))
    sharpes = (rets - r_f) / vols
    return float(np.max(sharpes))


def fast_non_dominated_sort(F: np.ndarray) -> list[list[int]]:
    """Fast non-dominated sorting (Deb et al., 2002) — vectorized NumPy domination matrix."""
    F = np.asarray(F, dtype=float)
    n = len(F)
    if n == 0:
        return []
    dom = np.all(F[:, None, :] <= F[None, :, :], axis=2) & np.any(F[:, None, :] < F[None, :, :], axis=2)
    n_dom = dom.sum(axis=0).astype(int)
    fronts = [np.flatnonzero(n_dom == 0).tolist()]

    i = 0
    while fronts[i]:
        next_front = []
        for p in fronts[i]:
            dominated_q = np.flatnonzero(dom[p])
            n_dom[dominated_q] -= 1
            for q in dominated_q:
                if n_dom[q] == 0:
                    next_front.append(int(q))
        i += 1
        fronts.append(next_front)

    return fronts[:-1]


def crowding_distance(F_front: np.ndarray) -> np.ndarray:
    """Menghitung crowding distance pada satu Pareto front."""
    m = len(F_front)
    if m <= 2:
        return np.full(m, np.inf)
    dist = np.zeros(m)
    for obj in range(F_front.shape[1]):
        order = np.argsort(F_front[:, obj])
        dist[order[0]] = np.inf
        dist[order[-1]] = np.inf
        f_min = F_front[order[0], obj]
        f_max = F_front[order[-1], obj]
        if f_max - f_min <= 1e-12:
            continue
        for k in range(1, m - 1):
            dist[order[k]] += (F_front[order[k + 1], obj] - F_front[order[k - 1], obj]) / (f_max - f_min)
    return dist


def run_nsga2(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Implementasi NSGA-II untuk BL-IV MOOP."""
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    n_assets = len(mu)

    # Inisialisasi populasi menggunakan distribusi Dirichlet (valid di simpleks)
    W = rng.dirichlet(np.ones(n_assets), size=pop_size)
    F = evaluate_population(W, mu, Sigma)

    history = []
    for gen in range(1, n_gen + 1):
        fronts = fast_non_dominated_sort(F)
        rank = np.zeros(pop_size, dtype=int)
        crowd = np.zeros(pop_size, dtype=float)
        for r_idx, front in enumerate(fronts):
            for idx in front:
                rank[idx] = r_idx
            cd = crowding_distance(F[front])
            for k, idx in enumerate(front):
                crowd[idx] = cd[k]

        # Binary tournament selection & variation
        offspring = []
        while len(offspring) < pop_size:
            def tournament():
                a, b = rng.integers(0, pop_size, size=2)
                if rank[a] < rank[b]:
                    return W[a]
                if rank[b] < rank[a]:
                    return W[b]
                return W[a] if crowd[a] >= crowd[b] else W[b]

            c1, c2 = sbx_and_mutate(tournament(), tournament(), rng)
            offspring.extend([c1, c2])
        W_off = np.array(offspring[:pop_size])
        F_off = evaluate_population(W_off, mu, Sigma)

        # Gabung (P + Q) & seleksi elitis pop_size terbaik
        W_comb = np.vstack([W, W_off])
        F_comb = np.vstack([F, F_off])
        comb_fronts = fast_non_dominated_sort(F_comb)

        new_idx = []
        for front in comb_fronts:
            if len(new_idx) + len(front) <= pop_size:
                new_idx.extend(front)
            else:
                cd = crowding_distance(F_comb[front])
                order = np.argsort(-cd)
                needed = pop_size - len(new_idx)
                new_idx.extend([front[k] for k in order[:needed]])
                break

        W = W_comb[new_idx]
        F = F_comb[new_idx]

        history.append(
            {
                "generation": gen,
                "algorithm": "NSGA-II",
                "bestSharpe": best_sharpe_ratio(F, r_f),
                "hypervolume": compute_hypervolume_2d(F, ref_point),
            }
        )

    elapsed = time.perf_counter() - t0
    nd = non_dominated_mask(F)
    return W[nd], F[nd], pd.DataFrame(history), elapsed


def run_moead(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    n_neighbors: int = 15,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Implementasi MOEA/D (Tchebycheff decomposition) untuk BL-IV MOOP."""
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    n_assets = len(mu)

    # Bobot dekomposisi seragam pada 2 objektif
    l1 = np.linspace(0.0, 1.0, pop_size)
    lambdas = np.column_stack([l1, 1.0 - l1])
    lambdas = np.maximum(lambdas, 1e-6)  # hindari nol mutlak pada Tchebycheff

    # Matriks tetangga berdasarkan jarak Euclidean antar vektor lambda
    dists = np.linalg.norm(lambdas[:, None, :] - lambdas[None, :, :], axis=2)
    B = np.argsort(dists, axis=1)[:, :n_neighbors]

    W = rng.dirichlet(np.ones(n_assets), size=pop_size)
    F = evaluate_population(W, mu, Sigma)

    z_ideal = np.min(F, axis=0)
    z_nadir = np.max(F, axis=0)

    def tchebycheff(f_vec: np.ndarray, lam: np.ndarray, z_star: np.ndarray, z_nad: np.ndarray) -> float:
        denom = np.maximum(z_nad - z_star, 1e-12)
        norm_diff = np.abs(f_vec - z_star) / denom
        return float(np.max(lam * norm_diff))

    history = []
    for gen in range(1, n_gen + 1):
        for i in range(pop_size):
            # Pilih 2 induk dari neighborhood B[i] (atau seluruh populasi dengan peluang kecil)
            if rng.random() < 0.9:
                pool = B[i]
            else:
                pool = np.arange(pop_size)
            p_idx = rng.choice(pool, size=2, replace=False)
            c1, _ = sbx_and_mutate(W[p_idx[0]], W[p_idx[1]], rng)
            f_child = evaluate_population(c1[None, :], mu, Sigma)[0]

            # Update titik ideal & nadir
            z_ideal = np.minimum(z_ideal, f_child)
            z_nadir = np.maximum(z_nadir, np.max(F, axis=0))

            # Update maksimal nr tetangga
            updated = 0
            for j in rng.permutation(B[i]):
                if tchebycheff(f_child, lambdas[j], z_ideal, z_nadir) <= tchebycheff(
                    F[j], lambdas[j], z_ideal, z_nadir
                ):
                    W[j] = c1
                    F[j] = f_child
                    updated += 1
                    if updated >= 2:
                        break

        history.append(
            {
                "generation": gen,
                "algorithm": "MOEA/D",
                "bestSharpe": best_sharpe_ratio(F, r_f),
                "hypervolume": compute_hypervolume_2d(F, ref_point),
            }
        )

    elapsed = time.perf_counter() - t0
    nd = non_dominated_mask(F)
    return W[nd], F[nd], pd.DataFrame(history), elapsed


def Multi_Objective_BPBO(
    objective_function,
    lower_bound,
    upper_bound,
    max_iter=10_000,
    max_FEs=10_000,
    Pi=0.7,
    pop_size=100,
    seed=42,
    stopping_criterion="max_FEs",
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective Bear-Prey / BPBO optimizer (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    if stopping_criterion not in ["max_FEs", "max_iter"]:
        raise ValueError("stopping_criterion harus 'max_FEs' atau 'max_iter'.")

    if stopping_criterion == "max_FEs" and max_FEs < pop_size:
        raise ValueError("max_FEs harus >= pop_size karena evaluasi populasi awal membutuhkan pop_size FEs.")

    Low = np.asarray(lower_bound, dtype=float)
    Up = np.asarray(upper_bound, dtype=float)

    if Low.ndim != 1 or Up.ndim != 1 or Low.shape != Up.shape:
        raise ValueError("lower_bound dan upper_bound harus berupa array 1D dengan dimensi yang sama.")

    dimension = Low.size

    if np.any(Low > Up):
        raise ValueError("Setiap lower_bound harus <= upper_bound.")

    def NonDominatedSort(Pop):
        return fast_non_dominated_sort(np.array([ind["Fit"] for ind in Pop], dtype=float))

    def CrowdingDistance(Pop, Front):
        distance = np.zeros(len(Front))
        if len(Front) <= 2:
            distance[:] = np.inf
            return distance

        FrontFit = np.array([Pop[i]["Fit"] for i in Front])
        n_obj = FrontFit.shape[1]

        for m in range(n_obj):
            order = np.argsort(FrontFit[:, m])
            distance[order[0]] = np.inf
            distance[order[-1]] = np.inf
            f_min = FrontFit[order[0], m]
            f_max = FrontFit[order[-1], m]
            if f_max == f_min:
                continue
            for j in range(1, len(Front) - 1):
                if not np.isinf(distance[order[j]]):
                    distance[order[j]] += (
                        FrontFit[order[j + 1], m] - FrontFit[order[j - 1], m]
                    ) / (f_max - f_min)
        return distance

    def EnvironmentalSelection(Pop):
        Fronts = NonDominatedSort(Pop)
        Select = []
        for Front in Fronts:
            if len(Select) + len(Front) <= pop_size:
                Select.extend(Front)
            else:
                distance = CrowdingDistance(Pop, Front)
                Order = np.argsort(-distance)
                Remaining = pop_size - len(Select)
                Select.extend(np.asarray(Front)[Order[:Remaining]])
                break
        return [Pop[i].copy() for i in Select]

    Pop = [{"Pos": np.random.uniform(Low, Up, dimension), "Fit": None} for _ in range(pop_size)]
    FEs = 0
    for i in range(pop_size):
        Pop[i]["Fit"] = np.asarray(objective_function(Pop[i]["Pos"]), dtype=float)
        FEs += 1
    n_obj = len(Pop[0]["Fit"])

    Fronts = NonDominatedSort(Pop)
    Front = Fronts[0]
    if len(Front) > 1:
        distance = CrowdingDistance(Pop, Front)
        idx = Front[np.argmax(distance)]
    else:
        idx = Front[0]
    Prey = {"Pos": Pop[idx]["Pos"].copy(), "Fit": Pop[idx]["Fit"].copy()}

    HisBestPos, HisBestFit = [], []
    HisPopPos, HisPopFit = [], []
    HisParetoPos, HisParetoFit = [], []
    HisIteration, HisFEs = [], []

    InitialFronts = NonDominatedSort(Pop)
    InitialFront = InitialFronts[0]
    ParetoPos = np.array([Pop[i]["Pos"].copy() for i in InitialFront])
    ParetoFit = np.array([Pop[i]["Fit"].copy() for i in InitialFront])

    HisPopPos.append(np.array([individual["Pos"].copy() for individual in Pop]))
    HisPopFit.append(np.array([individual["Fit"].copy() for individual in Pop]))
    HisParetoPos.append(ParetoPos.copy())
    HisParetoFit.append(ParetoFit.copy())
    HisIteration.append(0)
    HisFEs.append(FEs)

    It = 0
    while True:
        if stopping_criterion == "max_iter" and It >= max_iter:
            break
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

        MeanPos = np.mean([individual["Pos"] for individual in Pop], axis=0)
        Fronts = NonDominatedSort(Pop)
        Front = Fronts[0]
        if len(Front) > 1:
            distance = CrowdingDistance(Pop, Front)
            idx = Front[np.argmax(distance)]
        else:
            idx = Front[0]
        Prey = {"Pos": Pop[idx]["Pos"].copy(), "Fit": Pop[idx]["Fit"].copy()}

        if stopping_criterion == "max_FEs":
            Remaining_FEs = max_FEs - FEs
            n_offspring = min(pop_size, Remaining_FEs)
        else:
            n_offspring = pop_size

        NewPop = []
        for i in range(n_offspring):
            NewSol = {"Pos": None, "Fit": None}
            if np.random.rand() < Pi:
                r1, r2 = np.random.rand(), np.random.rand()
                if r1 < r2:
                    M00 = round(1 + np.random.rand())
                    NewSol["Pos"] = Pop[i]["Pos"] + np.random.rand(dimension) * (Prey["Pos"] - M00 * Pop[i]["Pos"])
                elif np.random.rand() < np.random.rand():
                    M01 = round(1 + np.random.rand())
                    NewSol["Pos"] = MeanPos + np.random.rand(dimension) * (Prey["Pos"] - M01 * MeanPos)
                else:
                    M02 = round(1 + np.random.rand())
                    NewSol["Pos"] = Pop[i]["Pos"] + np.random.rand(dimension) * (Pop[i]["Pos"] - Pop[pop_size - 1]["Pos"]) * M02
            else:
                NewSol["Pos"] = Pop[i]["Pos"] + np.random.rand() * np.random.uniform(Low, Up, dimension)

            NewSol["Pos"] = np.maximum(NewSol["Pos"], Low)
            NewSol["Pos"] = np.minimum(NewSol["Pos"], Up)
            NewSol["Fit"] = np.asarray(objective_function(NewSol["Pos"]), dtype=float)
            FEs += 1
            NewPop.append(NewSol.copy())

        CombinePop = Pop + NewPop
        Pop = EnvironmentalSelection(CombinePop)

        Fronts = NonDominatedSort(Pop)
        Front = Fronts[0]
        ParetoPos = np.array([Pop[i]["Pos"].copy() for i in Front])
        ParetoFit = np.array([Pop[i]["Fit"].copy() for i in Front])

        if len(Front) > 1:
            distance = CrowdingDistance(Pop, Front)
            idx = Front[np.argmax(distance)]
        else:
            idx = Front[0]
        Prey = {"Pos": Pop[idx]["Pos"].copy(), "Fit": Pop[idx]["Fit"].copy()}

        HisBestPos.append(Prey["Pos"].copy())
        HisBestFit.append(Prey["Fit"].copy())
        HisPopPos.append(np.array([individual["Pos"].copy() for individual in Pop]))
        HisPopFit.append(np.array([individual["Fit"].copy() for individual in Pop]))
        HisParetoPos.append(ParetoPos.copy())
        HisParetoFit.append(ParetoFit.copy())

        It += 1
        HisIteration.append(It)
        HisFEs.append(FEs)

        if (expected_simple_returns is not None and Sigma_MBS is not None) and (
            (FEs % 3000 == 0) or (stopping_criterion == "max_FEs" and FEs >= max_FEs)
        ):
            CurrentParetoPos = ParetoPos.copy()
            WeightSums = np.sum(CurrentParetoPos, axis=1, keepdims=True)
            CurrentWeights = np.divide(
                CurrentParetoPos,
                WeightSums,
                out=np.full_like(CurrentParetoPos, 1.0 / dimension),
                where=WeightSums > 0,
            )
            CurrentReturns = CurrentWeights @ expected_simple_returns
            CurrentVariances = np.einsum("bi,ij,bj->b", CurrentWeights, Sigma_MBS, CurrentWeights)
            CurrentRisks = np.sqrt(np.maximum(CurrentVariances, 0.0))
            CurrentSharpe = np.divide(
                CurrentReturns - RISK_FREE_RATE,
                CurrentRisks,
                out=np.full_like(CurrentReturns, np.nan),
                where=CurrentRisks > 0,
            )
            ValidSharpe = np.isfinite(CurrentSharpe)
            MaxSharpeRatio = float(np.max(CurrentSharpe[ValidSharpe])) if np.any(ValidSharpe) else np.nan
            print(f"[MO-BPBO] Iter {It:>4d} | FEs = {FEs:>6d} | Best Sharpe = {MaxSharpeRatio:.6f}")

        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

    Fronts = NonDominatedSort(Pop)
    Front = Fronts[0]
    ParetoPos = np.array([Pop[i]["Pos"].copy() for i in Front])
    ParetoFit = np.array([Pop[i]["Fit"].copy() for i in Front])

    History = {
        "iteration": np.asarray(HisIteration),
        "FEs": np.asarray(HisFEs),
        "population_pos": HisPopPos,
        "population_fit": HisPopFit,
        "pareto_pos": HisParetoPos,
        "pareto_fit": HisParetoFit,
        "best_pos": np.asarray(HisBestPos).reshape(-1, dimension),
        "best_fit": np.asarray(HisBestFit).reshape(-1, n_obj),
    }
    return ParetoPos, ParetoFit, np.asarray(HisBestFit).reshape(-1, n_obj), History


def run_mobpbo(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    Pi: float = 0.7,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MO-BPBO untuk BL-IV MOOP dengan evaluasi metrik per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_BPBO(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        max_iter=n_gen,
        Pi=Pi,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["population_fit"][gen]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MO-BPBO",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def CCO_NonDominatedSort(PopFit):
    """CCO Non-Dominated Sorting."""
    PopFit = np.asarray(PopFit, dtype=float)
    fronts = fast_non_dominated_sort(PopFit)
    Rank = np.zeros(len(PopFit), dtype=int)
    for r, front in enumerate(fronts):
        Rank[front] = r
    return [np.asarray(f, dtype=int) for f in fronts], Rank


def CCO_CrowdingDistance(PopFit, Front):
    """CCO Crowding Distance."""
    PopFit = np.asarray(PopFit, dtype=float)
    Front = np.asarray(Front, dtype=int)
    N = len(Front)
    Distance = np.zeros(N, dtype=float)

    if N == 0:
        return Distance
    if N <= 2:
        Distance[:] = np.inf
        return Distance

    NumberObjectives = PopFit.shape[1]
    for m in range(NumberObjectives):
        ObjectiveValues = PopFit[Front, m]
        SortedOrder = np.argsort(ObjectiveValues)
        SortedFront = Front[SortedOrder]

        Distance[SortedOrder[0]] = np.inf
        Distance[SortedOrder[-1]] = np.inf

        ObjectiveMin = ObjectiveValues[SortedOrder[0]]
        ObjectiveMax = ObjectiveValues[SortedOrder[-1]]
        if ObjectiveMax == ObjectiveMin:
            continue

        for i in range(1, N - 1):
            if np.isinf(Distance[SortedOrder[i]]):
                continue
            PreviousValue = PopFit[SortedFront[i - 1], m]
            NextValue = PopFit[SortedFront[i + 1], m]
            Distance[SortedOrder[i]] += (NextValue - PreviousValue) / (ObjectiveMax - ObjectiveMin)
    return Distance


def CCO_BoundaryMapping(Position, Low, Up):
    """CCO Boundary Mapping."""
    Position = np.asarray(Position, dtype=float).copy()
    Low = np.asarray(Low, dtype=float)
    Up = np.asarray(Up, dtype=float)

    OutOfBounds = ~np.isfinite(Position) | (Position < Low) | (Position > Up)
    if np.any(OutOfBounds):
        Position[OutOfBounds] = np.random.uniform(
            Low[OutOfBounds] if Low.ndim > 0 else Low,
            Up[OutOfBounds] if Up.ndim > 0 else Up,
        )
    Position = np.clip(Position, Low, Up)
    return Position


def CCO_EnvironmentalSelection(PopPos, PopFit, pop_size):
    """CCO Environmental Selection."""
    PopPos = np.asarray(PopPos, dtype=float)
    PopFit = np.asarray(PopFit, dtype=float)
    Fronts, _ = CCO_NonDominatedSort(PopFit)

    SelectedIndices = []
    for Front in Fronts:
        Front = np.asarray(Front, dtype=int)
        Remaining = pop_size - len(SelectedIndices)
        if Remaining <= 0:
            break
        if len(Front) <= Remaining:
            SelectedIndices.extend(Front.tolist())
        else:
            CrowdingDistance = CCO_CrowdingDistance(PopFit, Front)
            SortedOrder = np.argsort(-CrowdingDistance)
            SelectedFront = Front[SortedOrder[:Remaining]]
            SelectedIndices.extend(SelectedFront.tolist())
            break

    SelectedIndices = np.asarray(SelectedIndices, dtype=int)
    return PopPos[SelectedIndices], PopFit[SelectedIndices]


def Multi_Objective_CCO(
    objective_function,
    lower_bound,
    upper_bound,
    dimension,
    max_iter,
    max_FEs,
    pop_size,
    seed,
    stopping_criterion,
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective CCO optimizer (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    if stopping_criterion not in ["max_FEs", "max_iter"]:
        raise ValueError("stopping_criterion harus 'max_FEs' atau 'max_iter'.")
    if stopping_criterion == "max_FEs" and max_FEs < pop_size:
        raise ValueError("max_FEs harus >= pop_size.")
    if pop_size % 2 != 0:
        raise ValueError("pop_size harus bernilai genap karena CCO menggunakan pembagian kelompok.")

    Low = np.full(dimension, lower_bound, dtype=float) if np.isscalar(lower_bound) else np.asarray(lower_bound, dtype=float)
    Up = np.full(dimension, upper_bound, dtype=float) if np.isscalar(upper_bound) else np.asarray(upper_bound, dtype=float)
    if Low.shape != (dimension,) or Up.shape != (dimension,):
        raise ValueError("Bounds harus berupa skalar atau array dengan panjang dimension.")

    NumberObjectives = None

    def EvaluateObjective(Position):
        nonlocal NumberObjectives
        Fit = np.asarray(objective_function(Position), dtype=float).reshape(-1)
        if NumberObjectives is None:
            NumberObjectives = len(Fit)
        elif len(Fit) != NumberObjectives:
            raise ValueError("Jumlah objektif harus konsisten untuk setiap solusi.")
        return Fit

    PopPos = np.random.rand(pop_size, dimension) * (Up - Low) + Low
    PopFit = np.asarray([EvaluateObjective(PopPos[i]) for i in range(pop_size)], dtype=float)

    FEs = pop_size
    It = 0
    KP = np.random.permutation(pop_size)[: pop_size // 2]
    K = 0.5

    Fronts, _ = CCO_NonDominatedSort(PopFit)
    FirstFront = np.asarray(Fronts[0], dtype=int)
    FirstFrontDistance = CCO_CrowdingDistance(PopFit, FirstFront)
    BestIdx = FirstFront[np.argmax(FirstFrontDistance)]

    BestPos = PopPos[BestIdx].copy()
    BestFit = PopFit[BestIdx].copy()
    ParetoPos = PopPos[FirstFront].copy()
    ParetoFit = PopFit[FirstFront].copy()

    HisPopPos = [PopPos.copy()]
    HisPopFit = [PopFit.copy()]
    HisParetoPos = [ParetoPos.copy()]
    HisParetoFit = [ParetoFit.copy()]
    HisIteration = [0]
    HisFEs = [FEs]
    HisBestPos = []
    HisBestFit = []

    Checkpoint = 3000

    while It < max_iter:
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

        MeanPos = np.mean(PopPos, axis=0)
        CenteredPos = PopPos - MeanPos
        CovMat = np.atleast_2d(np.cov(CenteredPos[pop_size // 2 - 1 :, :], rowvar=False))
        CovMat = np.nan_to_num(CovMat, nan=0.0, posinf=0.0, neginf=0.0)
        _, EigenVector = np.linalg.eigh(CovMat)
        PCAPos = PopPos @ EigenVector

        a1 = 1
        a2 = 1
        n_offspring = min(pop_size, max_FEs - FEs) if stopping_criterion == "max_FEs" else pop_size
        NewPos = np.zeros((n_offspring, dimension))
        NewFit = np.zeros((n_offspring, NumberObjectives))
        Alpha = (np.cos((It + 1) * np.pi / max_iter) + 1) / 3 + 0.2

        for j in range(n_offspring):
            U = (np.random.rand(dimension) > Alpha)
            r = np.random.rand()
            r1 = Alpha

            if j in KP:
                Idx1 = np.random.randint(0, j + 1)
                Idx2 = np.random.randint(0, j + 1)
                Idx3 = np.random.randint(0, j + 1)
                Idx4 = np.random.randint(0, pop_size)
                NewPCAPos = U * PCAPos[Idx1, :] + (1 - U) * (
                    PCAPos[j, :] * r1
                    + PCAPos[Idx2, :] * (1 - r1)
                    + r * (PCAPos[Idx3, :] - PCAPos[Idx4, :] + (1 - r) * (PCAPos[Idx3, :] - PCAPos[Idx4, :]))
                )
                NewPos[j, :] = NewPCAPos @ EigenVector.T
            else:
                Idx1 = np.random.randint(0, j + 1)
                Idx2 = np.random.randint(0, j + 1)
                Idx3 = np.random.randint(0, j + 1)
                Idx4 = np.random.randint(0, pop_size)
                NewPos[j, :] = U * PopPos[Idx1, :] + (1 - U) * (
                    PopPos[j, :] * r1
                    + PopPos[Idx2, :] * (1 - r1)
                    + r * (PopPos[Idx3, :] - PopPos[Idx4, :])
                    + (1 - r) * (PopPos[Idx3, :] - PopPos[Idx4, :])
                )

            NewPos[j, :] = CCO_BoundaryMapping(NewPos[j, :], Low, Up)
            NewFit[j, :] = EvaluateObjective(NewPos[j, :])
            FEs += 1

            DominatesParent = np.all(NewFit[j] <= PopFit[j]) and np.any(NewFit[j] < PopFit[j])
            if DominatesParent:
                if j in KP:
                    a1 += 1
                else:
                    a2 += 1

        K = (a1 / K) / ((a1 / K) + (a2 / (1 - K)))
        K = np.clip(K, 0.3, 0.7)
        KP_Size = int(round(K * pop_size))
        KP_Size = np.clip(KP_Size, 1, pop_size - 1)
        KP = np.random.permutation(pop_size)[:KP_Size]

        CombinedPos = np.vstack((PopPos, NewPos))
        CombinedFit = np.vstack((PopFit, NewFit))
        PopPos, PopFit = CCO_EnvironmentalSelection(CombinedPos, CombinedFit, pop_size)

        Fronts, _ = CCO_NonDominatedSort(PopFit)
        FirstFront = np.asarray(Fronts[0], dtype=int)
        ParetoPos = PopPos[FirstFront].copy()
        ParetoFit = PopFit[FirstFront].copy()

        FirstFrontDistance = CCO_CrowdingDistance(PopFit, FirstFront)
        BestIdx = FirstFront[np.argmax(FirstFrontDistance)]
        BestPos = PopPos[BestIdx].copy()
        BestFit = PopFit[BestIdx].copy()

        HisBestPos.append(BestPos.copy())
        HisBestFit.append(BestFit.copy())
        HisPopPos.append(PopPos.copy())
        HisPopFit.append(PopFit.copy())
        HisParetoPos.append(ParetoPos.copy())
        HisParetoFit.append(ParetoFit.copy())

        It += 1
        HisIteration.append(It)
        HisFEs.append(FEs)

        if (expected_simple_returns is not None and Sigma_MBS is not None) and (
            (FEs >= Checkpoint) or (stopping_criterion == "max_FEs" and FEs >= max_FEs) or (It >= max_iter)
        ):
            CurrentParetoPos = ParetoPos.copy()
            WeightSums = np.sum(CurrentParetoPos, axis=1, keepdims=True)
            CurrentWeights = np.divide(
                CurrentParetoPos,
                WeightSums,
                out=np.full_like(CurrentParetoPos, 1.0 / dimension),
                where=WeightSums > 0,
            )
            CurrentReturns = CurrentWeights @ expected_simple_returns
            CurrentVariances = np.einsum("bi,ij,bj->b", CurrentWeights, Sigma_MBS, CurrentWeights)
            CurrentRisks = np.sqrt(np.maximum(CurrentVariances, 0.0))
            CurrentSharpe = np.divide(
                CurrentReturns - RISK_FREE_RATE,
                CurrentRisks,
                out=np.full_like(CurrentReturns, np.nan),
                where=CurrentRisks > 0,
            )
            ValidSharpe = np.flatnonzero(np.isfinite(CurrentSharpe))
            BestSR = float(CurrentSharpe[ValidSharpe[np.argmax(CurrentSharpe[ValidSharpe])]]) if len(ValidSharpe) > 0 else np.nan
            print(f"[MO-CCO]  Iter {It:>4d} | FEs = {FEs:>6d} | Best Sharpe = {BestSR:.6f}")
            while Checkpoint <= FEs:
                Checkpoint += 3000

        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

    Fronts, _ = CCO_NonDominatedSort(PopFit)
    FirstFront = np.asarray(Fronts[0], dtype=int)
    ParetoPos = PopPos[FirstFront].copy()
    ParetoFit = PopFit[FirstFront].copy()
    SortIdx = np.argsort(ParetoFit[:, 0])
    ParetoPos = ParetoPos[SortIdx]
    ParetoFit = ParetoFit[SortIdx]

    History = {
        "iteration": np.asarray(HisIteration),
        "FEs": np.asarray(HisFEs),
        "population_pos": HisPopPos,
        "population_fit": HisPopFit,
        "pareto_pos": HisParetoPos,
        "pareto_fit": HisParetoFit,
        "best_pos": np.asarray(HisBestPos).reshape(-1, dimension),
        "best_fit": np.asarray(HisBestFit).reshape(-1, NumberObjectives),
    }
    return ParetoPos, ParetoFit, np.asarray(HisBestFit).reshape(-1, NumberObjectives), History


def run_mocco(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MO-CCO untuk BL-IV MOOP dengan evaluasi metrik per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_CCO(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        dimension=n_assets,
        max_iter=n_gen,
        max_FEs=n_gen * pop_size,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["population_fit"][gen]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MO-CCO",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def Multi_Objective_BCO(
    objective_function,
    lower_bound,
    upper_bound,
    dimension,
    max_iter,
    max_FEs,
    pop_size,
    seed,
    stopping_criterion,
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective BCO optimizer (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    Low = np.full(dimension, lower_bound, dtype=float) if np.isscalar(lower_bound) else np.asarray(lower_bound, dtype=float)
    Up = np.full(dimension, upper_bound, dtype=float) if np.isscalar(upper_bound) else np.asarray(upper_bound, dtype=float)

    if max_FEs is None:
        max_FEs = max_iter * pop_size + pop_size

    if stopping_criterion not in ["max_FEs", "max_iter"]:
        raise ValueError("stopping_criterion must be either 'max_FEs' or 'max_iter'")

    PopPos = np.random.rand(pop_size, dimension) * (Up - Low) + Low
    PopFit = np.array([objective_function(x) for x in PopPos], dtype=float)

    FEs = pop_size
    Iteration = 0
    n_obj = PopFit.shape[1]

    def NonDominatedSort(PopFit_arr):
        return fast_non_dominated_sort(np.asarray(PopFit_arr, dtype=float))

    def CrowdingDistance(PopFit_arr, Front):
        distance = np.zeros(len(Front))
        if len(Front) <= 2:
            distance[:] = np.inf
            return distance

        FrontFit = PopFit_arr[Front]
        for m in range(n_obj):
            order = np.argsort(FrontFit[:, m])
            distance[order[0]] = np.inf
            distance[order[-1]] = np.inf
            f_min = FrontFit[order[0], m]
            f_max = FrontFit[order[-1], m]
            if f_max == f_min:
                continue
            for j in range(1, len(Front) - 1):
                if not np.isinf(distance[order[j]]):
                    distance[order[j]] += (FrontFit[order[j + 1], m] - FrontFit[order[j - 1], m]) / (f_max - f_min)
        return distance

    Fronts = NonDominatedSort(PopFit)
    Crowd = np.zeros(pop_size)
    for Front in Fronts:
        distance = CrowdingDistance(PopFit, Front)
        for j, idx in enumerate(Front):
            Crowd[idx] = distance[j]

    Front = Fronts[0]
    if len(Front) > 1:
        distance = CrowdingDistance(PopFit, Front)
        idx = Front[np.argmax(distance)]
    else:
        idx = Front[0]

    BestPos = PopPos[idx].copy()
    BestFit = PopFit[idx].copy()

    HisBestPos = np.zeros((max_iter, dimension))
    HisBestFit = np.zeros((max_iter, n_obj))
    HisPopPos, HisPopFit = [], []
    HisParetoPos, HisParetoFit = [], []
    HisIteration, HisFEs = [], []

    InitialFronts = NonDominatedSort(PopFit)
    InitialFront = InitialFronts[0]
    ParetoPos = PopPos[InitialFront].copy()
    ParetoFit = PopFit[InitialFront].copy()

    HisPopPos.append(PopPos.copy())
    HisPopFit.append(PopFit.copy())
    HisParetoPos.append(ParetoPos.copy())
    HisParetoFit.append(ParetoFit.copy())
    HisIteration.append(0)
    HisFEs.append(FEs)

    for It in range(max_iter):
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

        progress = (It + 1) / max_iter
        Alpha0 = 1 + 80 * progress + 0.02 * (10 * progress) ** 3
        A0 = np.sin(np.pi / 2 * (1 - progress))

        NewPopPos = []
        NewPopFit = []

        for i in range(pop_size):
            if stopping_criterion == "max_FEs" and FEs >= max_FEs:
                break

            Alpha = 1 + (2 * np.random.rand() - 1) / Alpha0
            A = (0.4 + 2 * np.log(1 / np.random.rand())) * A0

            if A > 1:
                if np.random.rand() > 0.5:
                    j = i
                    while j == i:
                        j = np.random.randint(pop_size)
                    r1 = np.random.rand()
                    if r1 < 0.8:
                        k = i
                        while k == i or k == j:
                            k = np.random.randint(pop_size)
                        P3 = np.mean(PopPos, axis=0) + 2 * np.random.randn() * (PopPos[k] - PopPos[j])
                    elif r1 > 0.9:
                        k = i
                        while k == i or k == j:
                            k = np.random.randint(pop_size)
                        d = np.random.randint(dimension)
                        P3 = PopPos[j] + 2 * np.random.randn() * (PopPos[k, d] - PopPos[j])
                    else:
                        k = i
                        while k == i:
                            k = np.random.randint(pop_size)
                        P3 = PopPos[j] + 2 * np.random.randn() * (Low + np.random.rand(dimension) * (Up - Low))

                    P0, P1, P2 = PopPos[i].copy(), PopPos[j].copy(), PopPos[k].copy()
                    NewPos = (
                        (1 - Alpha) ** 3 * P0
                        + 3 * (1 - Alpha) ** 2 * Alpha * P1
                        + 3 * (1 - Alpha) * Alpha**2 * P2
                        + Alpha**3 * P3
                    )
                else:
                    j = i
                    while j == i:
                        j = np.random.randint(pop_size)
                    P0, P1 = PopPos[i].copy(), PopPos[j].copy()
                    if np.random.rand() > 0.5:
                        P2 = PopPos[i] + np.random.randn() * (BestPos - PopPos[j])
                    else:
                        P2 = PopPos[i] + np.random.randn() * (np.mean(PopPos, axis=0) - PopPos[j])
                    NewPos = (1 - Alpha) ** 2 * P0 + 2 * (1 - Alpha) * Alpha * P1 + Alpha**2 * P2
            else:
                if np.random.rand() > 0.5:
                    j = i
                    while j == i:
                        j = np.random.randint(pop_size)
                    P0 = PopPos[i].copy()
                    if np.random.rand() < 0.5:
                        P1 = BestPos + (PopPos[j] - PopPos[i]) / 2
                    else:
                        P1 = BestPos - (PopPos[j] + PopPos[i]) / 2
                    NewPos = (1 - Alpha) * P0 + Alpha * P1
                else:
                    if np.random.rand() > 0.5:
                        P0 = PopPos[i].copy()
                        MeanPos = np.mean(PopPos, axis=0)
                        if np.random.rand() > 0.5:
                            P1 = MeanPos + np.random.randn() * (PopPos[i] - MeanPos)
                        else:
                            P1 = MeanPos + np.random.randn() * MeanPos
                        NewPos = (1 - Alpha) * P0 + Alpha * P1
                    else:
                        P0 = PopPos[i].copy()
                        P1 = PopPos[i].copy()
                        for j in range(dimension):
                            if np.random.rand() > 0.5:
                                k = i
                                while k == i:
                                    k = np.random.randint(pop_size)
                                P1[j] = (1 - Alpha) * PopPos[i, j] + Alpha * PopPos[k, j]
                        NewPos = (1 - Alpha) * P0 + Alpha * P1

            NewPos = np.clip(NewPos, Low, Up)
            NewFit = np.asarray(objective_function(NewPos), dtype=float)
            FEs += 1
            NewPopPos.append(NewPos.copy())
            NewPopFit.append(NewFit.copy())

        if len(NewPopPos) == 0:
            break

        NewPopPos = np.asarray(NewPopPos, dtype=float)
        NewPopFit = np.asarray(NewPopFit, dtype=float)

        CombinePos = np.vstack((PopPos, NewPopPos))
        CombineFit = np.vstack((PopFit, NewPopFit))

        Fronts = NonDominatedSort(CombineFit)
        SelectIdx = []
        for Front in Fronts:
            if len(SelectIdx) + len(Front) <= pop_size:
                SelectIdx.extend(Front)
            else:
                distance = CrowdingDistance(CombineFit, Front)
                Order = np.argsort(-distance)
                Remaining = pop_size - len(SelectIdx)
                SelectIdx.extend(np.asarray(Front)[Order[:Remaining]])
                break

        PopPos = CombinePos[SelectIdx].copy()
        PopFit = CombineFit[SelectIdx].copy()

        Fronts = NonDominatedSort(PopFit)
        Front = Fronts[0]
        ParetoPos = PopPos[Front].copy()
        ParetoFit = PopFit[Front].copy()

        if len(Front) > 1:
            distance = CrowdingDistance(PopFit, Front)
            idx = Front[np.argmax(distance)]
        else:
            idx = Front[0]

        BestPos = PopPos[idx].copy()
        BestFit = PopFit[idx].copy()

        HisBestPos[It] = BestPos.copy()
        HisBestFit[It] = BestFit.copy()
        Iteration = It + 1

        HisPopPos.append(PopPos.copy())
        HisPopFit.append(PopFit.copy())
        HisParetoPos.append(ParetoPos.copy())
        HisParetoFit.append(ParetoFit.copy())
        HisIteration.append(Iteration)
        HisFEs.append(FEs)

        if (expected_simple_returns is not None and Sigma_MBS is not None) and (
            (FEs % 3000 == 0) or (stopping_criterion == "max_FEs" and FEs >= max_FEs)
        ):
            CurrentParetoPos = PopPos[Front].copy()
            WeightSums = np.sum(CurrentParetoPos, axis=1, keepdims=True)
            CurrentWeights = np.divide(
                CurrentParetoPos,
                WeightSums,
                out=np.full_like(CurrentParetoPos, 1.0 / dimension),
                where=WeightSums > 0,
            )
            CurrentReturns = CurrentWeights @ expected_simple_returns
            CurrentVariances = np.einsum("bi,ij,bj->b", CurrentWeights, Sigma_MBS, CurrentWeights)
            CurrentRisks = np.sqrt(np.maximum(CurrentVariances, 0.0))
            CurrentSharpe = np.divide(
                CurrentReturns - RISK_FREE_RATE,
                CurrentRisks,
                out=np.full_like(CurrentReturns, np.nan),
                where=CurrentRisks > 0,
            )
            ValidSharpe = np.isfinite(CurrentSharpe)
            MaxSharpeRatio = float(np.max(CurrentSharpe[ValidSharpe])) if np.any(ValidSharpe) else np.nan
            print(f"[MO-BCO]  Iter {Iteration:>4d} | FEs = {FEs:>6d} | Best Sharpe = {MaxSharpeRatio:.6f}")

        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

    Fronts = NonDominatedSort(PopFit)
    Front = Fronts[0]
    ParetoPos = PopPos[Front].copy()
    ParetoFit = PopFit[Front].copy()

    History = {
        "iteration": np.asarray(HisIteration),
        "FEs": np.asarray(HisFEs),
        "population_pos": HisPopPos,
        "population_fit": HisPopFit,
        "pareto_pos": HisParetoPos,
        "pareto_fit": HisParetoFit,
        "best_pos": HisBestPos[:Iteration].copy(),
        "best_fit": HisBestFit[:Iteration].copy(),
    }
    return ParetoPos, ParetoFit, HisBestFit[:Iteration].copy(), History


def run_mobco(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MO-BCO untuk BL-IV MOOP dengan evaluasi metrik per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_BCO(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        dimension=n_assets,
        max_iter=n_gen,
        max_FEs=n_gen * pop_size,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["population_fit"][gen]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MO-BCO",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def DRA_NonDominatedSort(PopFit):
    """DRA Non-Dominated Sorting (delegated to vectorized fast_non_dominated_sort)."""
    return fast_non_dominated_sort(np.asarray(PopFit, dtype=float))


def DRA_CrowdingDistance(PopFit, Front):
    """DRA Crowding Distance."""
    FrontSize = len(Front)
    Distance = np.zeros(FrontSize, dtype=float)
    if FrontSize <= 2:
        Distance[:] = np.inf
        return Distance

    FrontFit = PopFit[Front]
    NumberObjectives = PopFit.shape[1]
    for m in range(NumberObjectives):
        SortedIdx = np.argsort(FrontFit[:, m])
        Distance[SortedIdx[0]] = np.inf
        Distance[SortedIdx[-1]] = np.inf
        FMin = FrontFit[SortedIdx[0], m]
        FMax = FrontFit[SortedIdx[-1], m]
        if FMax == FMin:
            continue
        for j in range(1, FrontSize - 1):
            if np.isinf(Distance[SortedIdx[j]]):
                continue
            Distance[SortedIdx[j]] += (FrontFit[SortedIdx[j + 1], m] - FrontFit[SortedIdx[j - 1], m]) / (FMax - FMin)
    return Distance


def DRA_EnvironmentalSelection(PopPos, PopFit, pop_size):
    """DRA Environmental Selection."""
    Fronts = DRA_NonDominatedSort(PopFit)
    SelectedIdx = []
    for Front in Fronts:
        if len(SelectedIdx) + len(Front) <= pop_size:
            SelectedIdx.extend(Front)
        else:
            Remaining = pop_size - len(SelectedIdx)
            if Remaining <= 0:
                break
            Distance = DRA_CrowdingDistance(PopFit, Front)
            SortedIdx = np.argsort(-Distance)
            SelectedIdx.extend(np.asarray(Front)[SortedIdx[:Remaining]].tolist())
            break
    SelectedIdx = np.asarray(SelectedIdx, dtype=int)
    return PopPos[SelectedIdx].copy(), PopFit[SelectedIdx].copy()


def DRA_BoundaryMapping(Position, Low, Up):
    """DRA Boundary Mapping."""
    return np.clip(Position, Low, Up)


def Multi_Objective_DRA(
    objective_function,
    lower_bound,
    upper_bound,
    dimension,
    max_iter,
    max_FEs,
    pop_size,
    seed,
    stopping_criterion,
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective Divine Religions Algorithm (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    if stopping_criterion not in ["max_FEs", "max_iter"]:
        raise ValueError("stopping_criterion must be 'max_FEs' or 'max_iter'.")

    Low = np.full(dimension, lower_bound, dtype=float) if np.isscalar(lower_bound) else np.asarray(lower_bound, dtype=float)
    Up = np.full(dimension, upper_bound, dtype=float) if np.isscalar(upper_bound) else np.asarray(upper_bound, dtype=float)

    MaxIteration = max_iter
    BPsize = min(pop_size, max_FEs) if stopping_criterion == "max_FEs" else pop_size
    BPSP = 0.5
    RP = 0.2

    PopPos = np.random.uniform(Low, Up, size=(BPsize, dimension))
    PopFit = np.array(
        [np.asarray(objective_function(PopPos[i]), dtype=float).reshape(-1) for i in range(BPsize)],
        dtype=float,
    )

    FEs = BPsize
    NumberObjectives = PopFit.shape[1]

    Fronts = DRA_NonDominatedSort(PopFit)
    Front = np.asarray(Fronts[0], dtype=int)
    ParetoPos = PopPos[Front].copy()
    ParetoFit = PopFit[Front].copy()

    HisIteration = [0]
    HisFEs = [FEs]
    HisPopPos = [PopPos.copy()]
    HisPopFit = [PopFit.copy()]
    HisParetoPos = [ParetoPos.copy()]
    HisParetoFit = [ParetoFit.copy()]
    HisBestPos = []
    HisBestFit = []

    def calc_metrics(cur_pareto_pos):
        WeightSums = np.sum(cur_pareto_pos, axis=1, keepdims=True)
        ParetoWeights = np.divide(
            cur_pareto_pos,
            WeightSums,
            out=np.full_like(cur_pareto_pos, 1.0 / dimension),
            where=WeightSums > 0,
        )
        ParetoReturns = ParetoWeights @ expected_simple_returns
        ParetoVariances = np.einsum("bi,ij,bj->b", ParetoWeights, Sigma_MBS, ParetoWeights)
        ParetoRisks = np.sqrt(np.maximum(ParetoVariances, 0.0))
        ParetoSR = np.divide(
            ParetoReturns - RISK_FREE_RATE,
            ParetoRisks,
            out=np.full_like(ParetoReturns, np.nan),
            where=ParetoRisks > 0,
        )
        ValidSR = ParetoSR[np.isfinite(ParetoSR)]
        MaxSR = float(np.max(ValidSR)) if len(ValidSR) > 0 else np.nan
        return MaxSR

    if expected_simple_returns is not None and Sigma_MBS is not None:
        MaxSR0 = calc_metrics(ParetoPos)
        print(f"[MO-DRA]  Iter {0:>4d} | FEs = {FEs:>6d} | Best Sharpe = {MaxSR0:.6f}")

    for It in range(max_iter):
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

        MP = (np.random.rand() * (1 - ((It + 1) / MaxIteration * 2)) * np.random.rand()) if MaxIteration > 0 else 0.0

        Fronts = DRA_NonDominatedSort(PopFit)
        FirstFront = Fronts[0]
        LeaderDistances = DRA_CrowdingDistance(PopFit, FirstFront)
        LeaderIdx = FirstFront[np.argmax(LeaderDistances)]
        LeaderPos = PopPos[LeaderIdx].copy()

        NewPosList = []
        NewFitList = []

        for i in range(BPsize):
            if stopping_criterion == "max_FEs" and FEs >= max_FEs:
                break

            if np.random.rand() <= BPSP:
                NewPos = LeaderPos * (np.random.rand() - np.cos(np.random.rand()))
            elif np.random.rand() <= MP:
                if np.random.rand() <= 0.5:
                    NewPos = PopPos[i] * np.cos(np.pi / 2) * (np.random.rand() - np.cos(np.random.rand()))
                else:
                    NewPos = PopPos[i] + np.random.rand() * (PopPos[i] - np.round(1 ** np.random.rand()) * PopPos[i])
            else:
                if np.random.rand() < (1 - MP):
                    NewPos = PopPos[i] * (1 - MP) + (1 - np.mean(PopPos[i])) - (
                        np.random.rand() - 4 * np.sin(np.sin(3.14 * np.random.rand()))
                    )
                else:
                    NewPos = (
                        PopPos[i]
                        * (np.random.rand() - 2 * np.random.rand() - np.mean(PopPos[i]))
                        * (2 * np.random.rand() - (1 - MP))
                    )

            NewPos = DRA_BoundaryMapping(NewPos, Low, Up)
            NewFit = np.asarray(objective_function(NewPos), dtype=float).reshape(-1)
            FEs += 1
            NewPosList.append(NewPos.copy())
            NewFitList.append(NewFit.copy())

        if (stopping_criterion == "max_FEs" and FEs < max_FEs) or stopping_criterion == "max_iter":
            Index = np.random.randint(0, BPsize)
            NewFollowerPos = PopPos[Index] * (np.random.rand() - np.sin(np.random.rand()))
            NewFollowerPos = DRA_BoundaryMapping(NewFollowerPos, Low, Up)
            NewFollowerFit = np.asarray(objective_function(NewFollowerPos), dtype=float).reshape(-1)
            FEs += 1
            NewPosList.append(NewFollowerPos.copy())
            NewFitList.append(NewFollowerFit.copy())

        if (stopping_criterion == "max_FEs" and FEs < max_FEs) or stopping_criterion == "max_iter":
            Index = np.random.randint(0, BPsize)
            if np.random.rand() >= RP:
                NewPos = PopPos[Index] + (1 - np.random.randn())
            else:
                NewPos = PopPos[Index] - (1 + np.random.randn())
            NewPos = DRA_BoundaryMapping(NewPos, Low, Up)
            NewFit = np.asarray(objective_function(NewPos), dtype=float).reshape(-1)
            FEs += 1
            NewPosList.append(NewPos.copy())
            NewFitList.append(NewFit.copy())

        if len(NewPosList) > 0:
            NewPosArray = np.asarray(NewPosList, dtype=float)
            NewFitArray = np.asarray(NewFitList, dtype=float)
            CombinedPos = np.vstack((PopPos, NewPosArray))
            CombinedFit = np.vstack((PopFit, NewFitArray))
            PopPos, PopFit = DRA_EnvironmentalSelection(CombinedPos, CombinedFit, BPsize)

        CurrentFronts = DRA_NonDominatedSort(PopFit)
        CurrentFront = np.asarray(CurrentFronts[0], dtype=int)
        ParetoPos = PopPos[CurrentFront].copy()
        ParetoFit = PopFit[CurrentFront].copy()

        CurrentDistances = DRA_CrowdingDistance(PopFit, CurrentFront.tolist())
        BestIdx = CurrentFront[np.argmax(CurrentDistances)]
        HisBestPos.append(PopPos[BestIdx].copy())
        HisBestFit.append(PopFit[BestIdx].copy())

        CompletedIteration = It + 1
        HisIteration.append(CompletedIteration)
        HisFEs.append(FEs)
        HisPopPos.append(PopPos.copy())
        HisPopFit.append(PopFit.copy())
        HisParetoPos.append(ParetoPos.copy())
        HisParetoFit.append(ParetoFit.copy())

        if expected_simple_returns is not None and Sigma_MBS is not None:
            IsFinal = (stopping_criterion == "max_FEs" and FEs >= max_FEs) or (
                stopping_criterion == "max_iter" and CompletedIteration >= max_iter
            )
            PreviousFEs = HisFEs[-2]
            if FEs // 3000 > PreviousFEs // 3000 or IsFinal:
                MaxSR = calc_metrics(ParetoPos)
                print(f"[MO-DRA]  Iter {CompletedIteration:>4d} | FEs = {FEs:>6d} | Best Sharpe = {MaxSR:.6f}")

        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

    Fronts = DRA_NonDominatedSort(PopFit)
    Front = np.asarray(Fronts[0], dtype=int)
    ParetoPos = PopPos[Front].copy()
    ParetoFit = PopFit[Front].copy()

    History = {
        "iteration": np.asarray(HisIteration),
        "FEs": np.asarray(HisFEs),
        "population_pos": HisPopPos,
        "population_fit": HisPopFit,
        "pareto_pos": HisParetoPos,
        "pareto_fit": HisParetoFit,
        "best_pos": np.asarray(HisBestPos).reshape(-1, dimension),
        "best_fit": np.asarray(HisBestFit).reshape(-1, NumberObjectives),
    }
    return ParetoPos, ParetoFit, History["best_fit"], History


def run_modra(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MO-DRA untuk BL-IV MOOP dengan evaluasi metrik per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_DRA(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        dimension=n_assets,
        max_iter=n_gen,
        max_FEs=n_gen * pop_size,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["population_fit"][gen]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MO-DRA",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def CGO_NonDominatedSort(PopFit):
    """CGO Non-Dominated Sorting (delegated to vectorized fast_non_dominated_sort)."""
    return fast_non_dominated_sort(np.asarray(PopFit, dtype=float))


def CGO_CrowdingDistance(PopFit, Front):
    """CGO Crowding Distance."""
    FrontSize = len(Front)
    Distance = np.zeros(FrontSize, dtype=float)
    if FrontSize <= 2:
        Distance[:] = np.inf
        return Distance

    FrontFit = PopFit[Front]
    NumberObjectives = PopFit.shape[1]
    for m in range(NumberObjectives):
        SortedIdx = np.argsort(FrontFit[:, m])
        Distance[SortedIdx[0]] = np.inf
        Distance[SortedIdx[-1]] = np.inf
        FMin = FrontFit[SortedIdx[0], m]
        FMax = FrontFit[SortedIdx[-1], m]
        if FMax == FMin:
            continue
        for j in range(1, FrontSize - 1):
            if np.isinf(Distance[SortedIdx[j]]):
                continue
            Distance[SortedIdx[j]] += (FrontFit[SortedIdx[j + 1], m] - FrontFit[SortedIdx[j - 1], m]) / (FMax - FMin)
    return Distance


def CGO_RankCrowdingOrder(PopFit):
    """CGO Pareto Rank and Crowding Order."""
    Fronts = CGO_NonDominatedSort(PopFit)
    Rank = np.full(len(PopFit), np.inf)
    Distance = np.zeros(len(PopFit), dtype=float)

    for r, Front in enumerate(Fronts):
        Rank[Front] = r
        FrontDistance = CGO_CrowdingDistance(PopFit, np.asarray(Front, dtype=int))
        Distance[Front] = FrontDistance

    Order = np.lexsort((-Distance, Rank))
    return Order, Rank, Distance, Fronts


def CGO_EnvironmentalSelection(PopPos, PopFit, pop_size):
    """CGO Environmental Selection."""
    Fronts = CGO_NonDominatedSort(PopFit)
    SelectedIdx = []

    for Front in Fronts:
        if len(SelectedIdx) + len(Front) <= pop_size:
            SelectedIdx.extend(Front)
        else:
            Remaining = pop_size - len(SelectedIdx)
            if Remaining <= 0:
                break
            Front = np.asarray(Front, dtype=int)
            Distance = CGO_CrowdingDistance(PopFit, Front)
            SortedIdx = np.argsort(-Distance)
            SelectedIdx.extend(Front[SortedIdx[:Remaining]].tolist())
            break

    SelectedIdx = np.asarray(SelectedIdx, dtype=int)
    return PopPos[SelectedIdx].copy(), PopFit[SelectedIdx].copy()


def CGO_BoundaryMapping(Position, Low, Up):
    """CGO Boundary Check."""
    return np.clip(Position, Low, Up)


def Multi_Objective_CGO(
    objective_function,
    lower_bound,
    upper_bound,
    dimension,
    max_iter,
    max_FEs,
    pop_size,
    seed,
    stopping_criterion,
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective Chaos Game Optimization (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    if stopping_criterion not in ["max_FEs", "max_iter"]:
        raise ValueError("stopping_criterion must be 'max_FEs' or 'max_iter'.")

    Low = np.full(dimension, lower_bound, dtype=float) if np.isscalar(lower_bound) else np.asarray(lower_bound, dtype=float)
    Up = np.full(dimension, upper_bound, dtype=float) if np.isscalar(upper_bound) else np.asarray(upper_bound, dtype=float)

    BPsize = pop_size
    Ns = int(np.floor(pop_size * 0.5))
    Ng = pop_size - Ns
    b = 0.8
    Dis = 16
    alpha = 2

    PopPos = np.random.rand(pop_size, dimension) * (Up - Low) + Low
    PopFit = np.asarray([objective_function(PopPos[i]) for i in range(pop_size)], dtype=float)
    if PopFit.ndim == 1:
        PopFit = PopFit.reshape(-1, 1)
    FEs = pop_size
    NumberObjectives = PopFit.shape[1]

    HisIteration, HisFEs = [], []
    HisPopPos, HisPopFit = [], []
    HisParetoPos, HisParetoFit = [], []
    HisBestPos, HisBestFit = [], []
    HisBestFitConvergence = []

    Fronts = CGO_NonDominatedSort(PopFit)
    FirstFront = np.asarray(Fronts[0], dtype=int)
    ParetoPos = PopPos[FirstFront].copy()
    ParetoFit = PopFit[FirstFront].copy()

    N_half = max(1, int(np.floor(pop_size * 0.5)))
    Order, Rank, Distance, Fronts = CGO_RankCrowdingOrder(PopFit)

    BestPos = PopPos[Order[0]].copy()
    SecondBest = PopPos[Order[1]].copy()
    ThirdBest = PopPos[Order[2]].copy()
    HalfBestMean = np.mean(PopPos[Order[:N_half]], axis=0)
    Pool = np.zeros((5, dimension), dtype=float)
    Pool[0, :] = BestPos
    Pool[1, :] = SecondBest
    Pool[2, :] = ThirdBest
    Pool[3, :] = HalfBestMean
    Pool[4, :] = np.mean(PopPos, axis=0)

    HisIteration.append(0)
    HisFEs.append(FEs)
    HisPopPos.append(PopPos.copy())
    HisPopFit.append(PopFit.copy())
    HisParetoPos.append(ParetoPos.copy())
    HisParetoFit.append(ParetoFit.copy())
    HisBestFitConvergence.append(np.min(ParetoFit, axis=0))

    tcut = max_iter / pop_size
    FECheckpoint = 3000
    LastPrintedFE = -1

    for It in range(max_iter):
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

        GR = np.random.randn(pop_size, dimension)
        V = 1 - 0.85 / (1 + np.exp(-10 * b * (2 * (It + 1) / max_iter - 1)))
        CentroidPos = np.mean(PopPos, axis=0)

        Index = np.arange(pop_size)
        Ns = min(max(Ns, 1), pop_size - 1)
        Ng = pop_size - Ns
        IndexS = np.random.choice(pop_size, Ns, replace=False)
        IndexG = np.setdiff1d(Index, IndexS)

        TempPos = PopPos.copy()

        for i in range(Ns):
            r1 = np.random.rand()
            k1 = np.random.randint(0, 5)
            idx = IndexS[i]
            for j in range(dimension):
                VecS1 = BestPos[j] - PopPos[idx, j]
                VecS2 = PopPos[idx, j] - CentroidPos[j]
                TempPos[idx, j] = Pool[k1, j] + GR[idx, j] * (r1 * VecS1 + (1 - r1) * VecS2)

        if Ng >= 1:
            for i in range(Ng):
                r2 = np.random.rand()
                idx = IndexG[i]
                for j in range(dimension):
                    VecG1 = BestPos[j] - TempPos[idx, j]
                    VecG2 = TempPos[idx, j] - CentroidPos[j]
                    TempPos[idx, j] = TempPos[idx, j] + V * GR[idx, j] * (r2 * VecG1 + (1 - r2) * VecG2)

            for k in range(Ng):
                idx_g = IndexG[k]
                Vec = np.zeros((pop_size, dimension), dtype=float)
                for i in range(pop_size):
                    Dist = np.sqrt(np.sum((TempPos[idx_g, :] - TempPos[i, :]) ** 2))
                    if i != idx_g and Dist < Dis:
                        Vec[i, :] = TempPos[idx_g, :] - TempPos[i, :]
                Freq = np.sum(Vec, axis=0)
                TempPos[idx_g, :] = TempPos[idx_g, :] + Freq * alpha

        TempPos = CGO_BoundaryMapping(TempPos, Low, Up)

        NewPosList = []
        NewFitList = []
        for i in range(pop_size):
            if stopping_criterion == "max_FEs" and FEs >= max_FEs:
                break
            NewFit = np.asarray(objective_function(TempPos[i, :]), dtype=float).reshape(-1)
            FEs += 1
            NewPosList.append(TempPos[i, :].copy())
            NewFitList.append(NewFit.copy())

        CurrentIter = It + 1
        if Ns < pop_size and np.isclose(CurrentIter / tcut, round(CurrentIter / tcut)):
            N_prune = max(1, int(np.floor(pop_size * 0.382)))
            Order, Rank, Distance, Fronts = CGO_RankCrowdingOrder(PopFit)
            PruneIdx = Order[-N_prune:]
            for idx in PruneIdx:
                if stopping_criterion == "max_FEs" and FEs >= max_FEs:
                    break
                RandomPos = np.random.rand(dimension) * (Up - Low) + Low
                RandomFit = np.asarray(objective_function(RandomPos), dtype=float).reshape(-1)
                FEs += 1
                NewPosList.append(RandomPos.copy())
                NewFitList.append(RandomFit.copy())
            Ns = min(Ns + 1, pop_size - 1)
            Ng = pop_size - Ns

        if len(NewPosList) > 0:
            NewPosArray = np.asarray(NewPosList, dtype=float)
            NewFitArray = np.asarray(NewFitList, dtype=float)
            CombinedPos = np.vstack((PopPos, NewPosArray))
            CombinedFit = np.vstack((PopFit, NewFitArray))
            PopPos, PopFit = CGO_EnvironmentalSelection(CombinedPos, CombinedFit, BPsize)

        Order, Rank, Distance, Fronts = CGO_RankCrowdingOrder(PopFit)
        BestPos = PopPos[Order[0]].copy()
        SecondBest = PopPos[Order[1]].copy()
        ThirdBest = PopPos[Order[2]].copy()
        HalfBestMean = np.mean(PopPos[Order[:N_half]], axis=0)
        Pool[0, :] = BestPos
        Pool[1, :] = SecondBest
        Pool[2, :] = ThirdBest
        Pool[3, :] = HalfBestMean
        Pool[4, :] = np.mean(PopPos, axis=0)

        Fronts = CGO_NonDominatedSort(PopFit)
        FirstFront = np.asarray(Fronts[0], dtype=int)
        ParetoPos = PopPos[FirstFront].copy()
        ParetoFit = PopFit[FirstFront].copy()

        HisBestFitConvergence.append(np.min(ParetoFit, axis=0))
        HisIteration.append(It + 1)
        HisFEs.append(FEs)
        HisPopPos.append(PopPos.copy())
        HisPopFit.append(PopFit.copy())
        HisParetoPos.append(ParetoPos.copy())
        HisParetoFit.append(ParetoFit.copy())
        HisBestPos.append(BestPos.copy())
        HisBestFit.append(PopFit[Order[0]].copy())

        if expected_simple_returns is not None and Sigma_MBS is not None:
            IsFinalCheckpoint = (stopping_criterion == "max_FEs" and FEs >= max_FEs) or (
                stopping_criterion == "max_iter" and It + 1 >= max_iter
            )
            IsFECheckpoint = FEs >= FECheckpoint
            if (IsFECheckpoint or IsFinalCheckpoint) and FEs != LastPrintedFE:
                WeightSums = np.sum(ParetoPos, axis=1, keepdims=True)
                Weights = np.divide(
                    ParetoPos,
                    WeightSums,
                    out=np.full_like(ParetoPos, 1.0 / dimension),
                    where=WeightSums > 0,
                )
                PortfolioReturns = Weights @ expected_simple_returns
                PortfolioVariances = np.einsum("bi,ij,bj->b", Weights, Sigma_MBS, Weights)
                PortfolioRisks = np.sqrt(np.maximum(PortfolioVariances, 0.0))
                PortfolioSharpe = np.divide(
                    PortfolioReturns - RISK_FREE_RATE,
                    PortfolioRisks,
                    out=np.full_like(PortfolioReturns, np.nan),
                    where=PortfolioRisks > 0,
                )
                ValidSharpe = np.flatnonzero(np.isfinite(PortfolioSharpe))
                MaxSR = float(np.max(PortfolioSharpe[ValidSharpe])) if len(ValidSharpe) > 0 else np.nan
                print(f"[MO-CGO]  Iter {It + 1:>4d} | FEs = {FEs:>6d} | Best Sharpe = {MaxSR:.6f}")
                LastPrintedFE = FEs
                while FECheckpoint <= FEs:
                    FECheckpoint += 3000

        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

    Fronts = CGO_NonDominatedSort(PopFit)
    FirstFront = np.asarray(Fronts[0], dtype=int)
    ParetoPos = PopPos[FirstFront].copy()
    ParetoFit = PopFit[FirstFront].copy()

    HisBestFitArray = np.asarray(HisBestFit, dtype=float).reshape(-1, NumberObjectives)
    HisBestPosArray = np.asarray(HisBestPos, dtype=float).reshape(-1, dimension)
    HisBestFitConvergence = np.asarray(HisBestFitConvergence, dtype=float).reshape(-1, NumberObjectives)

    History = {
        "iteration": np.asarray(HisIteration, dtype=int),
        "FEs": np.asarray(HisFEs, dtype=int),
        "population_pos": HisPopPos,
        "population_fit": HisPopFit,
        "pareto_pos": HisParetoPos,
        "pareto_fit": HisParetoFit,
        "best_pos": HisBestPosArray,
        "best_fit": HisBestFitArray,
    }
    return ParetoPos, ParetoFit, HisBestFitConvergence, History


def run_mocgo(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MO-CGO untuk BL-IV MOOP dengan evaluasi metrik per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_CGO(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        dimension=n_assets,
        max_iter=n_gen,
        max_FEs=n_gen * pop_size,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["population_fit"][min(gen, len(History["population_fit"]) - 1)]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MO-CGO",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def EEFO_NonDominatedSort(PopFit):
    """EEFO Non-Dominated Sorting."""
    PopFit = np.asarray(PopFit, dtype=float)
    pop_size = len(PopFit)
    DominatedSet = [[] for _ in range(pop_size)]
    DominationCount = np.zeros(pop_size, dtype=int)
    Fronts = [[]]

    for p in range(pop_size):
        for q in range(pop_size):
            if p == q:
                continue
            if np.all(PopFit[p] <= PopFit[q]) and np.any(PopFit[p] < PopFit[q]):
                DominatedSet[p].append(q)
            elif np.all(PopFit[q] <= PopFit[p]) and np.any(PopFit[q] < PopFit[p]):
                DominationCount[p] += 1
        if DominationCount[p] == 0:
            Fronts[0].append(p)

    FrontIndex = 0
    while FrontIndex < len(Fronts) and len(Fronts[FrontIndex]) > 0:
        NextFront = []
        for p in Fronts[FrontIndex]:
            for q in DominatedSet[p]:
                DominationCount[q] -= 1
                if DominationCount[q] == 0:
                    NextFront.append(q)
        if len(NextFront) > 0:
            Fronts.append(NextFront)
        FrontIndex += 1
    return Fronts


def EEFO_CrowdingDistance(PopFit, Front):
    """EEFO Crowding Distance."""
    PopFit = np.asarray(PopFit, dtype=float)
    Front = np.asarray(Front, dtype=int)
    Distance = np.zeros(len(Front), dtype=float)

    if len(Front) == 0:
        return Distance
    if len(Front) <= 2:
        Distance[:] = np.inf
        return Distance

    FrontFit = PopFit[Front]
    n_objectives = PopFit.shape[1]
    for m in range(n_objectives):
        SortOrder = np.argsort(FrontFit[:, m])
        Distance[SortOrder[0]] = np.inf
        Distance[SortOrder[-1]] = np.inf
        FMin = FrontFit[SortOrder[0], m]
        FMax = FrontFit[SortOrder[-1], m]
        if FMax == FMin:
            continue
        for j in range(1, len(Front) - 1):
            if np.isinf(Distance[SortOrder[j]]):
                continue
            Distance[SortOrder[j]] += (FrontFit[SortOrder[j + 1], m] - FrontFit[SortOrder[j - 1], m]) / (FMax - FMin)
    return Distance


def EEFO_EnvironmentalSelection(PopPos, PopFit, pop_size):
    """EEFO Environmental Selection."""
    Fronts = EEFO_NonDominatedSort(PopFit)
    Selected = []
    for Front in Fronts:
        if len(Selected) + len(Front) <= pop_size:
            Selected.extend(Front)
        else:
            Remaining = pop_size - len(Selected)
            if Remaining > 0:
                Distance = EEFO_CrowdingDistance(PopFit, Front)
                SortedOrder = np.argsort(-Distance)
                Selected.extend(np.asarray(Front, dtype=int)[SortedOrder[:Remaining]])
            break
    Selected = np.asarray(Selected, dtype=int)
    return PopPos[Selected].copy(), PopFit[Selected].copy()


def EEFO_levy_flight(dimension, beta=1.5):
    """Levy flight helper untuk MO-EEFO."""
    sigma_u = (
        math.gamma(1 + beta)
        * np.sin(np.pi * beta / 2)
        / (math.gamma((1 + beta) / 2) * beta * 2 ** ((beta - 1) / 2))
    ) ** (1 / beta)
    u = np.random.normal(0, sigma_u, dimension)
    v = np.random.normal(0, 1, dimension)
    return u / (np.abs(v) ** (1 / beta))


def EEFO_SpaceBound(NewPos, Up, Low):
    """Boundary check untuk MO-EEFO."""
    NewPos = np.asarray(NewPos, dtype=float).copy()
    return np.minimum(np.maximum(NewPos, Low), Up)


def Multi_Objective_EEFO(
    objective_function,
    lower_bound,
    upper_bound,
    dimension,
    max_iter,
    max_FEs,
    pop_size,
    seed,
    stopping_criterion,
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective Electric Eel Foraging Optimization (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    if stopping_criterion not in ("max_iter", "max_FEs"):
        raise ValueError("stopping_criterion must be 'max_iter' or 'max_FEs'.")

    Low = np.full(dimension, lower_bound, dtype=float) if np.isscalar(lower_bound) else np.asarray(lower_bound, dtype=float)
    Up = np.full(dimension, upper_bound, dtype=float) if np.isscalar(upper_bound) else np.asarray(upper_bound, dtype=float)

    PopPos = np.random.rand(pop_size, dimension) * (Up - Low) + Low
    PopFit = np.asarray([objective_function(PopPos[i]) for i in range(pop_size)], dtype=float)

    n_objectives = PopFit.shape[1]
    FEs = pop_size
    HisBestFit = np.full((max_iter + 1, n_objectives), np.nan, dtype=float)

    History = {
        "iteration": [],
        "FEs": [],
        "population_pos": [],
        "population_fit": [],
        "pareto_pos": [],
        "pareto_fit": [],
        "best_pos": [],
        "best_fit": [],
        "SR": [],
        "HV": [],
        "Risk": [],
        "Return": [],
    }

    Fronts = EEFO_NonDominatedSort(PopFit)
    FirstFront = np.asarray(Fronts[0], dtype=int)
    Distance = EEFO_CrowdingDistance(PopFit, FirstFront)
    BestIdx = FirstFront[np.argmax(Distance)]
    BestPos = PopPos[BestIdx].copy()
    BestFit = PopFit[BestIdx].copy()
    HisBestFit[0] = BestFit.copy()
    ParetoPos = PopPos[FirstFront].copy()
    ParetoFit = PopFit[FirstFront].copy()

    History["iteration"].append(0)
    History["FEs"].append(FEs)
    History["population_pos"].append(PopPos.copy())
    History["population_fit"].append(PopFit.copy())
    History["pareto_pos"].append(ParetoPos.copy())
    History["pareto_fit"].append(ParetoFit.copy())
    History["best_pos"].append(BestPos.copy())
    History["best_fit"].append(BestFit.copy())

    Iteration = 0
    for It in range(max_iter):
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

        Fronts = EEFO_NonDominatedSort(PopFit)
        Rank = np.full(pop_size, np.inf)
        Crowding = np.zeros(pop_size, dtype=float)
        for FrontRank, Front in enumerate(Fronts):
            Front = np.asarray(Front, dtype=int)
            Rank[Front] = FrontRank
            Crowding[Front] = EEFO_CrowdingDistance(PopFit, Front)

        FirstFront = np.asarray(Fronts[0], dtype=int)
        Distance = EEFO_CrowdingDistance(PopFit, FirstFront)
        BestIdx = FirstFront[np.argmax(Distance)]
        BestPos = PopPos[BestIdx].copy()
        BestFit = PopFit[BestIdx].copy()

        MeanPos = np.mean(PopPos, axis=0)
        DirectVector = np.zeros((pop_size, dimension))
        E0 = 4 * np.sin(1 - (It + 1) / max_iter)

        OffspringPos = []
        OffspringFit = []

        for i in range(pop_size):
            if stopping_criterion == "max_FEs" and FEs >= max_FEs:
                break

            E = E0 * np.log(1 / max(np.random.rand(), np.finfo(float).tiny))

            if dimension == 1:
                DirectVector[i, :] = 1
            else:
                RandNum = int(np.ceil((max_iter - (It + 1)) / max_iter * np.random.rand() * (dimension - 2) + 2))
                RandDim = np.random.permutation(dimension)
                DirectVector[i, RandDim[:RandNum]] = 1

            Candidates = np.delete(np.arange(pop_size), i)
            j = np.random.choice(Candidates)
            Better = Rank[j] < Rank[i] or (Rank[j] == Rank[i] and Crowding[j] > Crowding[i])

            if E > 1:
                if Better:
                    if np.random.rand() > 0.5:
                        NewPos = PopPos[j, :] + np.random.randn() * DirectVector[i, :] * (MeanPos - PopPos[i, :])
                    else:
                        Xr = np.random.rand(dimension) * (Up - Low) + Low
                        NewPos = PopPos[j, :] + np.random.randn() * DirectVector[i, :] * (Xr - PopPos[i, :])
                else:
                    if np.random.rand() > 0.5:
                        NewPos = PopPos[i, :] + np.random.randn() * DirectVector[i, :] * (MeanPos - PopPos[j, :])
                    else:
                        Xr = np.random.rand(dimension) * (Up - Low) + Low
                        NewPos = PopPos[i, :] + np.random.randn() * DirectVector[i, :] * (Xr - PopPos[j, :])
            else:
                RandomState = np.random.rand()
                if RandomState < 1 / 3:
                    Alpha = 2 * (np.exp(1) - np.exp((It + 1) / max_iter)) * np.sin(2 * np.pi * np.random.rand())
                    Rn = np.random.randint(0, pop_size)
                    Rd = np.random.randint(0, dimension)
                    if not np.isscalar(lower_bound):
                        Span = Up[Rd] - Low[Rd]
                        z = (PopPos[Rn, Rd] - Low[Rd]) / Span if Span != 0 else 0.0
                        Z = Low + z * (Up - Low)
                    else:
                        Z = PopPos[Rn, Rd] * np.ones(dimension)
                    Ri = Z + Alpha * np.abs(Z - BestPos)
                    NewPos = Ri + np.random.randn() * (Ri - np.round(np.random.rand()) * PopPos[i, :])
                elif RandomState > 2 / 3:
                    Rn = np.random.randint(0, pop_size)
                    Rd = np.random.randint(0, dimension)
                    if not np.isscalar(lower_bound):
                        Span = Up[Rd] - Low[Rd]
                        z = (PopPos[Rn, Rd] - Low[Rd]) / Span if Span != 0 else 0.0
                        Z = Low + z * (Up - Low)
                    else:
                        Z = PopPos[Rn, Rd] * np.ones(dimension)
                    Alpha = 2 * (np.exp(1) - np.exp((It + 1) / max_iter)) * np.sin(2 * np.pi * np.random.rand())
                    Ri = Z + Alpha * np.abs(Z - BestPos)
                    Beta = 2 * (np.exp(1) - np.exp((It + 1) / max_iter)) * np.sin(2 * np.pi * np.random.rand())
                    Hr = BestPos + Beta * np.abs(MeanPos - BestPos)
                    L = 0.01 * EEFO_levy_flight(dimension)
                    NewPos = -np.random.rand() * Ri + np.random.rand() * Hr - L * (Hr - PopPos[i, :])
                else:
                    Beta = 2 * (np.exp(1) - np.exp((It + 1) / max_iter)) * np.sin(2 * np.pi * np.random.rand())
                    Hprey = BestPos + Beta * np.abs(MeanPos - BestPos)
                    r4 = np.random.rand()
                    Eta = np.exp(r4 * (1 - (It + 1)) / max_iter) * np.cos(2 * np.pi * r4)
                    NewPos = Hprey + Eta * (Hprey - np.round(np.random.rand()) * PopPos[i, :])

            NewPos = EEFO_SpaceBound(NewPos, Up, Low)
            NewFit = np.asarray(objective_function(NewPos), dtype=float)
            FEs += 1
            if not np.all(np.isfinite(NewFit)):
                continue
            OffspringPos.append(NewPos.copy())
            OffspringFit.append(NewFit.copy())

        if len(OffspringPos) > 0:
            OffspringPos = np.asarray(OffspringPos, dtype=float)
            OffspringFit = np.asarray(OffspringFit, dtype=float)
            CombinedPos = np.vstack((PopPos, OffspringPos))
            CombinedFit = np.vstack((PopFit, OffspringFit))
            PopPos, PopFit = EEFO_EnvironmentalSelection(CombinedPos, CombinedFit, pop_size)

        Fronts = EEFO_NonDominatedSort(PopFit)
        ParetoIdx = np.asarray(Fronts[0], dtype=int)
        CurrentParetoPos = PopPos[ParetoIdx].copy()
        CurrentParetoFit = PopFit[ParetoIdx].copy()

        Distance = EEFO_CrowdingDistance(PopFit, ParetoIdx)
        BestIdx = ParetoIdx[np.argmax(Distance)]
        BestPos = PopPos[BestIdx].copy()
        BestFit = PopFit[BestIdx].copy()
        HisBestFit[It + 1] = BestFit.copy()

        Iteration = It + 1
        History["iteration"].append(Iteration)
        History["FEs"].append(FEs)
        History["population_pos"].append(PopPos.copy())
        History["population_fit"].append(PopFit.copy())
        History["pareto_pos"].append(CurrentParetoPos.copy())
        History["pareto_fit"].append(CurrentParetoFit.copy())
        History["best_pos"].append(BestPos.copy())
        History["best_fit"].append(BestFit.copy())

        if (expected_simple_returns is not None and Sigma_MBS is not None) and (
            (FEs % 3000 == 0) or (Iteration == max_iter) or (stopping_criterion == "max_FEs" and FEs >= max_FEs)
        ):
            WeightSums = np.sum(CurrentParetoPos, axis=1, keepdims=True)
            ParetoWeights = np.divide(
                CurrentParetoPos,
                WeightSums,
                out=np.full_like(CurrentParetoPos, 1.0 / dimension),
                where=WeightSums > 0,
            )
            ParetoReturns = ParetoWeights @ expected_simple_returns
            ParetoVariances = np.einsum("bi,ij,bj->b", ParetoWeights, Sigma_MBS, ParetoWeights)
            ParetoRisks = np.sqrt(np.maximum(ParetoVariances, 0.0))
            ParetoSR = np.divide(
                ParetoReturns - RISK_FREE_RATE,
                ParetoRisks,
                out=np.full_like(ParetoReturns, np.nan),
                where=ParetoRisks > 0,
            )
            ValidSR = np.isfinite(ParetoSR)
            MaxSR = float(np.max(ParetoSR[ValidSR])) if np.any(ValidSR) else np.nan
            print(f"[MO-EEFO] Iter {Iteration:>4d} | FEs = {FEs:>6d} | Best Sharpe = {MaxSR:.6f}")

        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

    Fronts = EEFO_NonDominatedSort(PopFit)
    ParetoIdx = np.asarray(Fronts[0], dtype=int)
    ParetoPos = PopPos[ParetoIdx].copy()
    ParetoFit = PopFit[ParetoIdx].copy()
    return ParetoPos, ParetoFit, HisBestFit[: Iteration + 1], History


def run_moeefo(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MO-EEFO untuk BL-IV MOOP dengan evaluasi metrik per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_EEFO(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        dimension=n_assets,
        max_iter=n_gen,
        max_FEs=(n_gen + 1) * pop_size,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["population_fit"][min(gen, len(History["population_fit"]) - 1)]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MO-EEFO",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def ECO_NonDominatedSort(PopFit):
    """ECO Non-Dominated Sorting."""
    PopFit = np.asarray(PopFit, dtype=float)
    fronts = fast_non_dominated_sort(PopFit)
    Rank = np.zeros(len(PopFit), dtype=int)
    for r, front in enumerate(fronts):
        Rank[front] = r + 1
    return fronts, Rank


def ECO_CrowdingDistance(PopFit, Front):
    """ECO Crowding Distance."""
    PopFit = np.asarray(PopFit, dtype=float)
    Distance = np.zeros(len(PopFit), dtype=float)
    if len(Front) == 0:
        return Distance
    if len(Front) <= 2:
        Distance[Front] = np.inf
        return Distance

    Front = np.asarray(Front, dtype=int)
    for m in range(PopFit.shape[1]):
        SortedIdx = Front[np.argsort(PopFit[Front, m])]
        Distance[SortedIdx[0]] = np.inf
        Distance[SortedIdx[-1]] = np.inf
        Fmin = PopFit[SortedIdx[0], m]
        Fmax = PopFit[SortedIdx[-1], m]
        if np.isclose(Fmax, Fmin):
            continue
        for j in range(1, len(SortedIdx) - 1):
            if np.isinf(Distance[SortedIdx[j]]):
                continue
            Distance[SortedIdx[j]] += (PopFit[SortedIdx[j + 1], m] - PopFit[SortedIdx[j - 1], m]) / (Fmax - Fmin)
    return Distance


def ECO_EnvironmentalSelection(PopPos, PopFit, pop_size):
    """ECO Environmental Selection."""
    PopPos = np.asarray(PopPos, dtype=float)
    PopFit = np.asarray(PopFit, dtype=float)
    Fronts, _ = ECO_NonDominatedSort(PopFit)
    Selected = []
    for Front in Fronts:
        if len(Selected) + len(Front) <= pop_size:
            Selected.extend(Front)
        else:
            Distance = ECO_CrowdingDistance(PopFit, Front)
            Remaining = pop_size - len(Selected)
            SortedFront = sorted(Front, key=lambda idx: Distance[idx], reverse=True)
            Selected.extend(SortedFront[:Remaining])
            break
    Selected = np.asarray(Selected, dtype=int)
    return PopPos[Selected].copy(), PopFit[Selected].copy()


def ECO_Roulette(PopFit, Number):
    """ECO Roulette Wheel Selection."""
    PopFit = np.asarray(PopFit, dtype=float)
    if len(PopFit) == 0:
        raise ValueError("Fitness array tidak boleh kosong.")
    Number = min(Number, len(PopFit))
    _, Rank = ECO_NonDominatedSort(PopFit)
    Probability = 1.0 / Rank.astype(float)
    Probability /= np.sum(Probability)
    return np.random.choice(len(PopFit), size=Number, replace=False, p=Probability)


def ECO_Boundmapping(NewPos, Low, Up):
    """ECO Boundary Mapping."""
    NewPos = np.asarray(NewPos, dtype=float).copy()
    return np.minimum(np.maximum(NewPos, Low), Up)


def Multi_Objective_ECO(
    objective_function,
    lower_bound,
    upper_bound,
    dimension,
    max_iter,
    max_FEs,
    pop_size,
    seed,
    stopping_criterion="max_FEs",
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective Ecosystem Optimization (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    if stopping_criterion not in ("max_iter", "max_FEs"):
        raise ValueError("stopping_criterion harus 'max_iter' atau 'max_FEs'.")

    Low = np.full(dimension, lower_bound, dtype=float) if np.isscalar(lower_bound) else np.asarray(lower_bound, dtype=float)
    Up = np.full(dimension, upper_bound, dtype=float) if np.isscalar(upper_bound) else np.asarray(upper_bound, dtype=float)
    if Low.shape != (dimension,) or Up.shape != (dimension,):
        raise ValueError("Bentuk lower_bound dan upper_bound harus sesuai dimension.")
    if np.any(Low >= Up):
        raise ValueError("Setiap lower_bound harus lebih kecil dari upper_bound.")

    P_producer = 0.2
    P_herbivore = 0.3
    P_carnivore = 0.3

    Pro_num = int(np.round(pop_size * P_producer))
    Her_num = int(np.round(pop_size * P_herbivore))
    Car_num = int(np.round(pop_size * P_carnivore))
    Omn_num = pop_size - Pro_num - Her_num - Car_num
    Dec_num = pop_size

    FE = 0
    NumberObjectives = None

    def Evaluate(Position):
        nonlocal FE, NumberObjectives
        if stopping_criterion == "max_FEs" and FE >= max_FEs:
            return None
        try:
            Fit = np.asarray(objective_function(Position.copy()), dtype=float).reshape(-1)
        except Exception:
            FE += 1
            return None
        FE += 1
        if Fit.size == 0 or not np.all(np.isfinite(Fit)):
            return None
        if NumberObjectives is None:
            NumberObjectives = len(Fit)
        if len(Fit) != NumberObjectives:
            return None
        return Fit

    PopPos = Low + (Up - Low) * np.random.rand(pop_size, dimension)
    InitialFit = []
    for i in range(pop_size):
        Fit = Evaluate(PopPos[i])
        if Fit is None:
            raise ValueError("Objective function menghasilkan nilai tidak valid pada inisialisasi.")
        InitialFit.append(Fit)
    PopFit = np.asarray(InitialFit, dtype=float)
    NumberObjectives = PopFit.shape[1]

    HisIteration, HisFEs = [], []
    HisPopPos, HisPopFit = [], []
    HisParetoPos, HisParetoFit = [], []
    HisBestPos, HisBestFit = [], []
    NextPrintFE = 3000

    ProducerPos = PopPos[:Pro_num].copy()
    ProducerFit = PopFit[:Pro_num].copy()
    HerStart, HerEnd = Pro_num, Pro_num + Her_num
    HerbivorePos = PopPos[HerStart:HerEnd].copy()
    HerbivoreFit = PopFit[HerStart:HerEnd].copy()
    CarStart, CarEnd = HerEnd, HerEnd + Car_num
    CarnivorePos = PopPos[CarStart:CarEnd].copy()
    CarnivoreFit = PopFit[CarStart:CarEnd].copy()
    OmnStart = CarEnd
    OmnivorePos = PopPos[OmnStart:].copy()
    OmnivoreFit = PopFit[OmnStart:].copy()
    DecomposerPos = PopPos.copy()
    DecomposerFit = PopFit.copy()

    Fronts, _ = ECO_NonDominatedSort(PopFit)
    FirstFront = Fronts[0]
    ParetoPos_t = PopPos[FirstFront].copy()
    ParetoFit_t = PopFit[FirstFront].copy()
    _, UniqueIdx = np.unique(np.round(ParetoFit_t, decimals=12), axis=0, return_index=True)
    UniqueIdx = np.sort(UniqueIdx)
    ParetoPos_t = ParetoPos_t[UniqueIdx]
    ParetoFit_t = ParetoFit_t[UniqueIdx]

    HisIteration.append(0)
    HisFEs.append(FE)
    HisPopPos.append(PopPos.copy())
    HisPopFit.append(PopFit.copy())
    HisParetoPos.append(ParetoPos_t.copy())
    HisParetoFit.append(ParetoFit_t.copy())

    for It in range(max_iter):
        if stopping_criterion == "max_FEs" and FE >= max_FEs:
            break

        G = np.zeros(dimension)
        for k in range(dimension):
            Sign = (-1) ** np.random.randint(1, 3)
            G[k] = 1 + 2 * np.random.rand() * np.exp(-9 * ((It + 1) / max_iter) ** 3) * Sign

        # (1) Producer Strategy
        if It != 0:
            CandidatePos = np.vstack([DecomposerPos, ProducerPos])
            CandidateFit = np.vstack([DecomposerFit, ProducerFit])
            ProducerPos, ProducerFit = ECO_EnvironmentalSelection(CandidatePos, CandidateFit, Pro_num)

        # (2) Herbivore Strategy
        r1 = ECO_Roulette(ProducerFit, 3)
        HerNewPos = []
        for i in range(Her_num):
            HerNew = HerbivorePos[i, :] + G * (
                np.random.rand() * (ProducerPos[r1[0], :] - HerbivorePos[i, :])
                + np.random.rand() * (ProducerPos[r1[1], :] - HerbivorePos[i, :])
                + np.random.rand() * (ProducerPos[r1[2], :] - HerbivorePos[i, :])
            )
            HerNewPos.append(ECO_Boundmapping(HerNew, Low, Up))
        HerNewPos = np.asarray(HerNewPos)
        HerNewFit = []
        for Position in HerNewPos:
            Fit = Evaluate(Position)
            if Fit is None:
                break
            HerNewFit.append(Fit)
        if len(HerNewFit) > 0:
            HerNewPos = HerNewPos[: len(HerNewFit)]
            HerbivorePos, HerbivoreFit = ECO_EnvironmentalSelection(
                np.vstack([HerbivorePos, HerNewPos]),
                np.vstack([HerbivoreFit, np.asarray(HerNewFit)]),
                Her_num,
            )

        # (3) Carnivore Strategy
        r2 = ECO_Roulette(HerbivoreFit, 3)
        CarNewPos = []
        for i in range(Car_num):
            CarNew = CarnivorePos[i, :] + G * (
                np.random.rand() * (HerbivorePos[r2[0], :] - CarnivorePos[i, :])
                + np.random.rand() * (HerbivorePos[r2[1], :] - CarnivorePos[i, :])
                + np.random.rand() * (HerbivorePos[r2[2], :] - CarnivorePos[i, :])
            )
            CarNewPos.append(ECO_Boundmapping(CarNew, Low, Up))
        CarNewPos = np.asarray(CarNewPos)
        CarNewFit = []
        for Position in CarNewPos:
            Fit = Evaluate(Position)
            if Fit is None:
                break
            CarNewFit.append(Fit)
        if len(CarNewFit) > 0:
            CarNewPos = CarNewPos[: len(CarNewFit)]
            CarnivorePos, CarnivoreFit = ECO_EnvironmentalSelection(
                np.vstack([CarnivorePos, CarNewPos]),
                np.vstack([CarnivoreFit, np.asarray(CarNewFit)]),
                Car_num,
            )

        # (4) Omnivore Strategy
        r3 = ECO_Roulette(ProducerFit, 1)[0]
        r4 = ECO_Roulette(HerbivoreFit, 1)[0]
        r5 = ECO_Roulette(CarnivoreFit, 2)
        OmnNewPos = []
        for i in range(Omn_num):
            OmnNew = OmnivorePos[i, :] + G * (
                np.random.rand() * (ProducerPos[r3, :] - OmnivorePos[i, :])
                + np.random.rand() * (HerbivorePos[r4, :] - OmnivorePos[i, :])
                + np.random.rand() * (CarnivorePos[r5[0], :] - OmnivorePos[i, :])
                + np.random.rand() * (CarnivorePos[r5[1], :] - OmnivorePos[i, :])
            )
            OmnNewPos.append(ECO_Boundmapping(OmnNew, Low, Up))
        OmnNewPos = np.asarray(OmnNewPos)
        OmnNewFit = []
        for Position in OmnNewPos:
            Fit = Evaluate(Position)
            if Fit is None:
                break
            OmnNewFit.append(Fit)
        if len(OmnNewFit) > 0:
            OmnNewPos = OmnNewPos[: len(OmnNewFit)]
            OmnivorePos, OmnivoreFit = ECO_EnvironmentalSelection(
                np.vstack([OmnivorePos, OmnNewPos]),
                np.vstack([OmnivoreFit, np.asarray(OmnNewFit)]),
                Omn_num,
            )

        # (5) Update Decomposer Population
        DecomposerPos = np.vstack([ProducerPos, HerbivorePos, CarnivorePos, OmnivorePos])
        DecomposerFit = np.vstack([ProducerFit, HerbivoreFit, CarnivoreFit, OmnivoreFit])
        Fronts, _ = ECO_NonDominatedSort(DecomposerFit)
        FirstFront = Fronts[0]
        Distance = ECO_CrowdingDistance(DecomposerFit, FirstFront)
        MinIdx = max(FirstFront, key=lambda idx: Distance[idx])
        DecNewPos = []

        for i in range(Dec_num):
            if stopping_criterion == "max_FEs" and FE + len(DecNewPos) >= max_FEs:
                break
            if np.random.rand() < 0.5:
                BestPosNeighbour = DecomposerPos[MinIdx, :] * np.random.rand(dimension)
                DecNew = BestPosNeighbour + (0.4 * np.random.rand() - 0.2) * (BestPosNeighbour - DecomposerPos[i, :])
            else:
                if np.random.rand() < 0.5:
                    DistanceToBest = np.linalg.norm(DecomposerPos[MinIdx, :] - DecomposerPos[i, :])
                    RandVec = 2 * np.random.rand(dimension) - 1
                    RandNorm = RandVec / (np.finfo(float).eps + np.linalg.norm(RandVec))
                    DecNew = DecomposerPos[i, :] + np.random.rand() * DistanceToBest * RandNorm
                else:
                    H = (1 - (It + 1) / (1.5 * max_iter)) ** (5 * (It + 1) / max_iter) * np.cos(np.pi * np.random.rand())
                    RandWalk = 2 / 3 * H * np.random.rand() * np.min(Low - Up)
                    Weight = np.random.rand()
                    DecNew = Weight * DecomposerPos[i, :] + (1 - Weight) * RandWalk
            DecNewPos.append(ECO_Boundmapping(DecNew, Low, Up))

        DecNewFit = []
        if len(DecNewPos) > 0:
            DecNewPos = np.asarray(DecNewPos)
            for Position in DecNewPos:
                Fit = Evaluate(Position)
                if Fit is None:
                    break
                DecNewFit.append(Fit)
            if len(DecNewFit) > 0:
                DecNewPos = DecNewPos[: len(DecNewFit)]
                DecomposerPos, DecomposerFit = ECO_EnvironmentalSelection(
                    np.vstack([DecomposerPos, DecNewPos]),
                    np.vstack([DecomposerFit, np.asarray(DecNewFit)]),
                    Dec_num,
                )

        Fronts, _ = ECO_NonDominatedSort(DecomposerFit)
        FirstFront = Fronts[0]
        Distance = ECO_CrowdingDistance(DecomposerFit, FirstFront)
        BestIdx = max(FirstFront, key=lambda idx: Distance[idx])
        BestPos = DecomposerPos[BestIdx].copy()
        BestFit = DecomposerFit[BestIdx].copy()
        HisBestPos.append(BestPos.copy())
        HisBestFit.append(BestFit.copy())

        CurrentPos = np.vstack([ProducerPos, HerbivorePos, CarnivorePos, OmnivorePos, DecomposerPos])
        CurrentFit = np.vstack([ProducerFit, HerbivoreFit, CarnivoreFit, OmnivoreFit, DecomposerFit])
        Fronts, _ = ECO_NonDominatedSort(CurrentFit)
        ParetoIdx_t = np.asarray(Fronts[0], dtype=int)
        ParetoPos_t = CurrentPos[ParetoIdx_t].copy()
        ParetoFit_t = CurrentFit[ParetoIdx_t].copy()
        _, UniqueIdx = np.unique(np.round(ParetoFit_t, decimals=12), axis=0, return_index=True)
        UniqueIdx = np.sort(UniqueIdx)
        ParetoPos_t = ParetoPos_t[UniqueIdx]
        ParetoFit_t = ParetoFit_t[UniqueIdx]

        HisIteration.append(It + 1)
        HisFEs.append(FE)
        HisPopPos.append(CurrentPos.copy())
        HisPopFit.append(CurrentFit.copy())
        HisParetoPos.append(ParetoPos_t.copy())
        HisParetoFit.append(ParetoFit_t.copy())

        if (expected_simple_returns is not None and Sigma_MBS is not None) and (
            (FE >= NextPrintFE) or (It + 1 >= max_iter) or (stopping_criterion == "max_FEs" and FE >= max_FEs)
        ):
            WeightSums_t = np.sum(ParetoPos_t, axis=1, keepdims=True)
            Weights_t = np.divide(
                ParetoPos_t,
                WeightSums_t,
                out=np.full_like(ParetoPos_t, 1.0 / dimension),
                where=WeightSums_t > 0,
            )
            Returns_t = Weights_t @ expected_simple_returns
            Variances_t = np.einsum("bi,ij,bj->b", Weights_t, Sigma_MBS, Weights_t)
            Risks_t = np.sqrt(np.maximum(Variances_t, 0.0))
            Sharpe_t = np.divide(
                Returns_t - RISK_FREE_RATE,
                Risks_t,
                out=np.full_like(Returns_t, np.nan),
                where=Risks_t > 0,
            )
            ValidSharpe_t = np.flatnonzero(np.isfinite(Sharpe_t))
            MaxSR = float(Sharpe_t[ValidSharpe_t].max()) if len(ValidSharpe_t) > 0 else np.nan
            print(f"[MO-ECO]  Iter {It + 1:>4d} | FEs = {FE:>6d} | Best Sharpe = {MaxSR:.6f}")
            while NextPrintFE <= FE:
                NextPrintFE += 3000

        if stopping_criterion == "max_FEs" and FE >= max_FEs:
            break

    FinalPos = np.vstack([ProducerPos, HerbivorePos, CarnivorePos, OmnivorePos, DecomposerPos])
    FinalFit = np.vstack([ProducerFit, HerbivoreFit, CarnivoreFit, OmnivoreFit, DecomposerFit])
    ParetoFronts, _ = ECO_NonDominatedSort(FinalFit)
    ParetoIdx = np.asarray(ParetoFronts[0], dtype=int)
    ParetoPos = FinalPos[ParetoIdx].copy()
    ParetoFit = FinalFit[ParetoIdx].copy()
    _, UniqueIdx = np.unique(np.round(ParetoFit, decimals=12), axis=0, return_index=True)
    UniqueIdx = np.sort(UniqueIdx)
    ParetoPos = ParetoPos[UniqueIdx]
    ParetoFit = ParetoFit[UniqueIdx]

    HisBestPos = np.asarray(HisBestPos, dtype=float).reshape(-1, dimension)
    HisBestFit = np.asarray(HisBestFit, dtype=float).reshape(-1, NumberObjectives)

    History = {
        "iteration": np.asarray(HisIteration, dtype=int),
        "FEs": np.asarray(HisFEs, dtype=int),
        "population_pos": HisPopPos,
        "population_fit": HisPopFit,
        "pareto_pos": HisParetoPos,
        "pareto_fit": HisParetoFit,
        "best_pos": HisBestPos,
        "best_fit": HisBestFit,
    }
    return ParetoPos, ParetoFit, HisBestFit, History


def run_moeco(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MO-ECO untuk BL-IV MOOP dengan evaluasi metrik per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_ECO(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        dimension=n_assets,
        max_iter=n_gen,
        max_FEs=10 * n_gen * pop_size,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["population_fit"][min(gen, len(History["population_fit"]) - 1)]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MO-ECO",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def Multi_Objective_MOPSO(
    objective_function,
    lower_bound,
    upper_bound,
    dimension,
    max_iter,
    max_FEs,
    pop_size,
    seed,
    stopping_criterion,
    expected_simple_returns=None,
    Sigma_MBS=None,
    RISK_FREE_RATE=0.04,
):
    """Multi-Objective Particle Swarm Optimization (sesuai implementasi user)."""
    if seed is not None:
        np.random.seed(seed)

    Low = np.full(dimension, lower_bound, dtype=float) if np.isscalar(lower_bound) else np.asarray(lower_bound, dtype=float)
    Up = np.full(dimension, upper_bound, dtype=float) if np.isscalar(upper_bound) else np.asarray(upper_bound, dtype=float)

    if max_FEs is None:
        max_FEs = max_iter * pop_size + pop_size
    if stopping_criterion not in ["max_FEs", "max_iter"]:
        raise ValueError("stopping_criterion must be either 'max_FEs' or 'max_iter'")
    if pop_size < 2:
        raise ValueError("pop_size must be at least 2 for MOPSO")
    if dimension < 1:
        raise ValueError("dimension must be at least 1")
    if max_iter < 0:
        raise ValueError("max_iter must be non-negative")
    if stopping_criterion == "max_FEs" and max_FEs < pop_size:
        raise ValueError("max_FEs must be greater than or equal to pop_size")
    if np.any(Up < Low):
        raise ValueError("Upper bounds must be greater than or equal to lower bounds")

    InertiaWeight = 0.7
    InertiaDamping = 0.99
    CognitiveCoefficient = 1.5
    SocialCoefficient = 1.5
    ArchiveSize = pop_size
    VelocityMax = 0.2 * (Up - Low)
    VelocityMin = -VelocityMax

    PopPos = np.random.rand(pop_size, dimension) * (Up - Low) + Low
    PopFit = np.array([objective_function(x) for x in PopPos], dtype=float)
    FEs = pop_size
    Iteration = 0
    n_obj = PopFit.shape[1]

    def NonDominatedSort(PopFit_arr):
        return fast_non_dominated_sort(np.asarray(PopFit_arr, dtype=float))

    def CrowdingDistance(PopFit_arr, Front):
        distance = np.zeros(len(Front))
        if len(Front) <= 2:
            distance[:] = np.inf
            return distance
        FrontFit = PopFit_arr[Front]
        for m in range(n_obj):
            order = np.argsort(FrontFit[:, m])
            distance[order[0]] = np.inf
            distance[order[-1]] = np.inf
            f_min = FrontFit[order[0], m]
            f_max = FrontFit[order[-1], m]
            if f_max == f_min:
                continue
            for j in range(1, len(Front) - 1):
                if not np.isinf(distance[order[j]]):
                    distance[order[j]] += (FrontFit[order[j + 1], m] - FrontFit[order[j - 1], m]) / (f_max - f_min)
        return distance

    def GetParetoFront(pos_arr, fit_arr):
        Fronts = NonDominatedSort(fit_arr)
        Front = Fronts[0]
        return pos_arr[Front].copy(), fit_arr[Front].copy()

    def UpdateArchive(ArchivePos, ArchiveFit, NewPos, NewFit):
        CombinePos = np.vstack((ArchivePos, NewPos))
        CombineFit = np.vstack((ArchiveFit, NewFit))
        _, UniqueIdx = np.unique(CombineFit, axis=0, return_index=True)
        UniqueIdx = np.sort(UniqueIdx)
        CombinePos = CombinePos[UniqueIdx]
        CombineFit = CombineFit[UniqueIdx]
        ParetoPos, ParetoFit = GetParetoFront(CombinePos, CombineFit)
        while len(ParetoPos) > ArchiveSize:
            Front = list(range(len(ParetoFit)))
            Distance = CrowdingDistance(ParetoFit, Front)
            FiniteDistance = np.where(np.isfinite(Distance), Distance, np.inf)
            RemoveIdx = np.argmin(FiniteDistance)
            ParetoPos = np.delete(ParetoPos, RemoveIdx, axis=0)
            ParetoFit = np.delete(ParetoFit, RemoveIdx, axis=0)
        return ParetoPos.copy(), ParetoFit.copy()

    def SelectLeader(ArchivePos, ArchiveFit):
        if len(ArchivePos) == 1:
            return ArchivePos[0].copy()
        Front = list(range(len(ArchiveFit)))
        Distance = CrowdingDistance(ArchiveFit, Front)
        FiniteDistance = np.where(np.isfinite(Distance), Distance, np.nan)
        if np.all(np.isnan(FiniteDistance)):
            Probabilities = np.full(len(ArchivePos), 1.0 / len(ArchivePos))
        else:
            MaxDistance = np.nanmax(FiniteDistance)
            Weights = np.where(np.isinf(Distance), MaxDistance + 1.0, Distance)
            Weights = np.maximum(Weights, 0.0)
            if np.sum(Weights) <= 0 or not np.all(np.isfinite(Weights)):
                Probabilities = np.full(len(ArchivePos), 1.0 / len(ArchivePos))
            else:
                Probabilities = Weights / np.sum(Weights)
        LeaderIdx = np.random.choice(len(ArchivePos), p=Probabilities)
        return ArchivePos[LeaderIdx].copy()

    def UpdatePersonalBest(CurrentPos, CurrentFit, PersonalBestPos, PersonalBestFit):
        NewPersonalBestPos = PersonalBestPos.copy()
        NewPersonalBestFit = PersonalBestFit.copy()
        for i in range(len(CurrentPos)):
            CurrentDominates = np.all(CurrentFit[i] <= PersonalBestFit[i]) and np.any(CurrentFit[i] < PersonalBestFit[i])
            PersonalDominates = np.all(PersonalBestFit[i] <= CurrentFit[i]) and np.any(PersonalBestFit[i] < CurrentFit[i])
            if CurrentDominates:
                NewPersonalBestPos[i] = CurrentPos[i].copy()
                NewPersonalBestFit[i] = CurrentFit[i].copy()
            elif not PersonalDominates:
                if np.random.rand() < 0.5:
                    NewPersonalBestPos[i] = CurrentPos[i].copy()
                    NewPersonalBestFit[i] = CurrentFit[i].copy()
        return NewPersonalBestPos, NewPersonalBestFit

    Velocity = np.random.uniform(VelocityMin, VelocityMax, size=(pop_size, dimension))
    PersonalBestPos = PopPos.copy()
    PersonalBestFit = PopFit.copy()

    ParetoPos, ParetoFit = GetParetoFront(PopPos, PopFit)
    ArchivePos, ArchiveFit = UpdateArchive(
        np.empty((0, dimension)), np.empty((0, n_obj)), ParetoPos, ParetoFit
    )

    Front = list(range(len(ArchiveFit)))
    Distance = CrowdingDistance(ArchiveFit, Front)
    idx = int(np.argmax(Distance))
    BestPos = ArchivePos[idx].copy()
    BestFit = ArchiveFit[idx].copy()

    HisBestPos = np.zeros((max_iter, dimension))
    HisBestFit = np.zeros((max_iter, n_obj))
    HisPopPos, HisPopFit = [], []
    HisParetoPos, HisParetoFit = [], []
    HisIteration, HisFEs = [], []

    HisPopPos.append(PopPos.copy())
    HisPopFit.append(PopFit.copy())
    HisParetoPos.append(ArchivePos.copy())
    HisParetoFit.append(ArchiveFit.copy())
    HisIteration.append(0)
    HisFEs.append(FEs)

    for It in range(max_iter):
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

        NewPopPos = PopPos.copy()
        NewPopFit = PopFit.copy()
        NewVelocity = Velocity.copy()
        EvaluatedIdx = []

        for i in range(pop_size):
            if stopping_criterion == "max_FEs" and FEs >= max_FEs:
                break
            Leader = SelectLeader(ArchivePos, ArchiveFit)
            r1 = np.random.rand(dimension)
            r2 = np.random.rand(dimension)
            NewVelocity[i] = (
                InertiaWeight * Velocity[i]
                + CognitiveCoefficient * r1 * (PersonalBestPos[i] - PopPos[i])
                + SocialCoefficient * r2 * (Leader - PopPos[i])
            )
            NewVelocity[i] = np.clip(NewVelocity[i], VelocityMin, VelocityMax)
            CandidatePos = np.clip(PopPos[i] + NewVelocity[i], Low, Up)
            CandidateFit = np.asarray(objective_function(CandidatePos), dtype=float)
            FEs += 1
            NewPopPos[i] = CandidatePos.copy()
            NewPopFit[i] = CandidateFit.copy()
            EvaluatedIdx.append(i)

        if len(EvaluatedIdx) == 0:
            break

        PopPos = NewPopPos.copy()
        PopFit = NewPopFit.copy()
        Velocity = NewVelocity.copy()

        PersonalBestPos, PersonalBestFit = UpdatePersonalBest(PopPos, PopFit, PersonalBestPos, PersonalBestFit)
        ArchivePos, ArchiveFit = UpdateArchive(ArchivePos, ArchiveFit, PopPos, PopFit)
        ParetoPos = ArchivePos.copy()
        ParetoFit = ArchiveFit.copy()

        Front = list(range(len(ArchiveFit)))
        Distance = CrowdingDistance(ArchiveFit, Front)
        idx = int(np.argmax(Distance))
        BestPos = ArchivePos[idx].copy()
        BestFit = ArchiveFit[idx].copy()

        Iteration = It + 1
        HisBestPos[It] = BestPos.copy()
        HisBestFit[It] = BestFit.copy()
        HisPopPos.append(PopPos.copy())
        HisPopFit.append(PopFit.copy())
        HisParetoPos.append(ParetoPos.copy())
        HisParetoFit.append(ParetoFit.copy())
        HisIteration.append(Iteration)
        HisFEs.append(FEs)

        if (expected_simple_returns is not None and Sigma_MBS is not None) and (
            (FEs % 3000 == 0) or (Iteration == max_iter) or (stopping_criterion == "max_FEs" and FEs >= max_FEs)
        ):
            CurrentParetoPos = ArchivePos.copy()
            CurrentWeightSums = np.sum(CurrentParetoPos, axis=1, keepdims=True)
            CurrentWeights = np.divide(
                CurrentParetoPos,
                CurrentWeightSums,
                out=np.full_like(CurrentParetoPos, 1.0 / dimension),
                where=CurrentWeightSums > 0,
            )
            CurrentReturns = CurrentWeights @ expected_simple_returns
            CurrentVariances = np.einsum("bi,ij,bj->b", CurrentWeights, Sigma_MBS, CurrentWeights)
            CurrentRisks = np.sqrt(np.maximum(CurrentVariances, 0.0))
            CurrentSharpe = np.divide(
                CurrentReturns - RISK_FREE_RATE,
                CurrentRisks,
                out=np.full_like(CurrentReturns, np.nan),
                where=CurrentRisks > 0,
            )
            ValidSharpe = np.isfinite(CurrentSharpe)
            MaxSR = float(np.max(CurrentSharpe[ValidSharpe])) if np.any(ValidSharpe) else np.nan
            print(f"[MOPSO]   Iter {Iteration:>4d} | FEs = {FEs:>6d} | Best Sharpe = {MaxSR:.6f}")

        InertiaWeight *= InertiaDamping
        if stopping_criterion == "max_FEs" and FEs >= max_FEs:
            break

    ParetoPos = ArchivePos.copy()
    ParetoFit = ArchiveFit.copy()
    History = {
        "iteration": np.asarray(HisIteration),
        "FEs": np.asarray(HisFEs),
        "population_pos": HisPopPos,
        "population_fit": HisPopFit,
        "pareto_pos": HisParetoPos,
        "pareto_fit": HisParetoFit,
        "best_pos": HisBestPos[:Iteration].copy() if Iteration > 0 else np.empty((0, dimension)),
        "best_fit": HisBestFit[:Iteration].copy() if Iteration > 0 else np.empty((0, n_obj)),
    }
    return ParetoPos, ParetoFit, History["best_fit"].copy(), History


def run_mopso(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    pop_size: int = 100,
    n_gen: int = 150,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, float]:
    """Wrapper MOPSO untuk BL-IV MOOP dengan evaluasi metrik pada Archive per generasi."""
    n_assets = len(mu)

    def objective_function(pos: np.ndarray) -> np.ndarray:
        w = repair_weights(pos)
        f1 = -float(w @ mu)
        f2 = float(w @ Sigma @ w)
        return np.array([f1, f2])

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, History = Multi_Objective_MOPSO(
        objective_function=objective_function,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        dimension=n_assets,
        max_iter=n_gen,
        max_FEs=(n_gen + 1) * pop_size,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    history_rows = []
    for gen in range(1, n_gen + 1):
        F_gen = History["pareto_fit"][min(gen, len(History["pareto_fit"]) - 1)]
        history_rows.append(
            {
                "generation": gen,
                "algorithm": "MOPSO",
                "bestSharpe": best_sharpe_ratio(F_gen, r_f),
                "hypervolume": compute_hypervolume_2d(F_gen, ref_point),
            }
        )

    W_nd = np.array([repair_weights(p) for p in ParetoPos])
    return W_nd, ParetoFit, pd.DataFrame(history_rows), elapsed


def main():
    parser = argparse.ArgumentParser(
        description="Perbandingan 9 algoritma metaheuristik pada BL-IV MOOP."
    )
    parser.add_argument("--assets-csv", default=str(CSV_DATA_DIR / "ftse100_bl_iv_assets.csv"))
    parser.add_argument("--pareto-csv", default=str(CSV_DATA_DIR / "ftse100_slsqp_pareto_front.csv"))
    parser.add_argument("--r-f", type=float, default=0.04)
    parser.add_argument("--pop-size", type=int, default=100)
    parser.add_argument("--n-gen", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-random", type=int, default=50_000, help="Jumlah random portfolios pada plot Pareto front.")
    parser.add_argument("--plot-only", action="store_true", help="Gunakan CSV yang sudah ada tanpa menjalankan ulang optimasi.")
    args = parser.parse_args()

    CSV_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    conv_csv = CSV_RESULTS_DIR / "single_run_convergence.csv"
    fronts_csv = CSV_RESULTS_DIR / "single_run_pareto_fronts.csv"
    pareto_png = FIGURES_DIR / "Pareto Front Comparison.png"

    df_assets = pd.read_csv(args.assets_csv)
    query_tickers = df_assets["queryTicker"].tolist()
    sigma_iv = df_assets["sigma_IV"].to_numpy(dtype=float)
    mu_bl_iv = (df_assets["mu_BL_IV_pct"] / 100.0).to_numpy(dtype=float)

    sigma_cache = str(CACHE_DIR / "ftse100_sigma_iv.npy")
    if os.path.exists(sigma_cache):
        Sigma_iv = np.load(sigma_cache)
    else:
        _, Sigma_iv = build_iv_covariance(query_tickers, sigma_iv, period="1y")
        np.save(sigma_cache, Sigma_iv)

    # Reference point bersama untuk Hypervolume (sedikit lebih buruk dari worst single stock)
    ref_point = np.array(
        [
            float(-np.min(mu_bl_iv) + 0.01),
            float(np.max(np.diag(Sigma_iv)) + 0.02),
        ]
    )

    runners = [
        ("NSGA-II", run_nsga2, {"color": "#1f77b4", "linestyle": "-", "marker": "o"}),
        ("MOEA/D", run_moead, {"color": "#d62728", "linestyle": "--", "marker": "^"}),
        ("MO-BPBO", run_mobpbo, {"color": "#2ca02c", "linestyle": "-.", "marker": "D"}),
        ("MO-CCO", run_mocco, {"color": "#9467bd", "linestyle": ":", "marker": "s"}),
        ("MO-BCO", run_mobco, {"color": "#ff7f0e", "linestyle": (0, (3, 1, 1, 1)), "marker": "P"}),
        ("MO-DRA", run_modra, {"color": "#8c564b", "linestyle": (0, (5, 2)), "marker": "v"}),
        ("MO-CGO", run_mocgo, {"color": "#17becf", "linestyle": (0, (3, 2, 1, 2)), "marker": "*"}),
        ("MO-ECO", run_moeco, {"color": "#bcbd22", "linestyle": (0, (4, 1, 2, 1)), "marker": "h"}),
        ("MOPSO", run_mopso, {"color": "#008080", "linestyle": (0, (2, 1)), "marker": "<"}),
    ]

    def front_to_df(F_nd: np.ndarray, algo_name: str) -> pd.DataFrame:
        rets = -F_nd[:, 0]
        vars_ = F_nd[:, 1]
        vols = np.sqrt(np.maximum(vars_, 0.0))
        sharpe = (rets - args.r_f) / np.maximum(vols, 1e-12)
        return pd.DataFrame(
            {
                "algorithm": algo_name,
                "expectedReturn": rets,
                "portfolioVariance": vars_,
                "portfolioVolatility": vols,
                "sharpeRatio": sharpe,
            }
        ).sort_values("portfolioVolatility")

    if args.plot_only:
        allowed = {name for name, _, _ in runners}
        hist_all = pd.read_csv(conv_csv)
        df_fronts = pd.read_csv(fronts_csv)
        hist_all = hist_all[hist_all["algorithm"].isin(allowed)].reset_index(drop=True)
        df_fronts = df_fronts[df_fronts["algorithm"].isin(allowed)].reset_index(drop=True)
        hist_all.to_csv(conv_csv, index=False)
        df_fronts.to_csv(fronts_csv, index=False)
        results = {
            name: {
                "hist": hist_all[hist_all["algorithm"] == name].reset_index(drop=True),
                "time": 0.0,
                "style": style,
            }
            for name, _, style in runners
        }
    else:
        results = {}
        for name, fn, style in runners:
            W_nd, F_nd, hist_df, elapsed = fn(
                mu_bl_iv, Sigma_iv, args.r_f, ref_point, pop_size=args.pop_size, n_gen=args.n_gen, seed=args.seed
            )
            results[name] = {
                "W": W_nd,
                "F": F_nd,
                "hist": hist_df,
                "time": elapsed,
                "style": style,
            }

        hist_all = pd.concat([results[name]["hist"] for name, _, _ in runners], ignore_index=True)
        hist_all.to_csv(conv_csv, index=False)

        df_fronts = pd.concat(
            [front_to_df(results[name]["F"], name) for name, _, _ in runners],
            ignore_index=True,
        )
        df_fronts.to_csv(fronts_csv, index=False)

    # Plot Perbandingan Pareto Front (9 Algoritma + 50.000 Random Portfolios + Single Stocks)
    rand_vols, rand_rets, rand_sharpes = generate_random_portfolios(
        mu_bl_iv, Sigma_iv, r_f=args.r_f, n_portfolios=args.n_random, seed=args.seed
    )
    df_assets_plot = df_assets.copy()
    df_assets_plot["paretoRank"] = compute_pareto_ranks(
        df_assets_plot, risk_col="sigma_IV_pct", ret_col="mu_BL_IV_pct"
    )

    plt.figure(figsize=(12.5, 7.8), dpi=300)
    ax = plt.gca()

    sc_rand = ax.scatter(
        rand_vols,
        rand_rets,
        c=rand_sharpes,
        cmap="YlGnBu",
        s=5,
        alpha=0.35,
        edgecolors="none",
        rasterized=True,
        zorder=1,
    )
    cbar = plt.colorbar(sc_rand, ax=ax, pad=0.02)
    cbar.set_label("Sharpe Ratio (Random Portfolios)", fontsize=22)
    cbar.ax.tick_params(labelsize=22)

    try:
        df_slsqp = pd.read_csv(args.pareto_csv)
        ax.plot(
            df_slsqp["portfolioVolatility"] * 100.0,
            df_slsqp["expectedReturn"] * 100.0,
            color="#111111",
            linewidth=2.4,
            zorder=2,
        )
    except FileNotFoundError:
        pass

    for zorder_idx, (name, _, style) in enumerate(sorted(runners, key=lambda x: x[0]), start=3):
        sub = df_fronts[df_fronts["algorithm"] == name].sort_values("portfolioVolatility")
        ax.plot(
            sub["portfolioVolatility"] * 100.0,
            sub["expectedReturn"] * 100.0,
            color=style["color"],
            linestyle=style["linestyle"],
            linewidth=2.0,
            alpha=0.90,
            label=name,
            zorder=zorder_idx,
        )

    # Tambahkan Single Stock FTSE 100 berdasarkan Pareto Rank (tanpa label legend)
    single_rank_specs = [
        (1, "*", 360, "#ffd700"),
        (2, "s", 110, "#ff7f0e"),
        (3, "^", 85, "#2ca02c"),
    ]
    base_z = 3 + len(runners)
    for rank, marker, size, color in single_rank_specs:
        sub_s = df_assets_plot[df_assets_plot["paretoRank"] == rank]
        if sub_s.empty:
            continue
        ax.scatter(
            sub_s["sigma_IV_pct"],
            sub_s["mu_BL_IV_pct"],
            s=size,
            color=color,
            marker=marker,
            edgecolors="black",
            linewidths=1.6,
            zorder=base_z,
        )

    other_s = df_assets_plot[df_assets_plot["paretoRank"] >= 4]
    if not other_s.empty:
        ax.scatter(
            other_s["sigma_IV_pct"],
            other_s["mu_BL_IV_pct"],
            s=60,
            color="#9467bd",
            marker="o",
            edgecolors="black",
            linewidths=1.6,
            zorder=base_z,
        )

    for row_idx, row in df_assets_plot.iterrows():
        dy = 0.24 if (row_idx % 2 == 0) else -0.38
        ax.annotate(
            row["lseTicker"],
            (row["sigma_IV_pct"], row["mu_BL_IV_pct"]),
            xytext=(6, dy * 13),
            textcoords="offset points",
            fontsize=13.5,
            fontweight="normal",
            color="#111111",
            alpha=0.95,
            zorder=base_z + 1,
        )

    ax.set_xlabel(r"Implied Volatility Risk $\sigma$ (%)", fontsize=26)
    ax.set_ylabel(r"Expected Return $\mu_{BSL}$ (%)", fontsize=26)
    ax.tick_params(axis="both", which="major", labelsize=24)
    ax.grid(True, linestyle=":", alpha=0.55)
    ax.legend(loc="upper left", frameon=True, fontsize=18.5, ncol=3, columnspacing=0.65, handletextpad=0.35, handlelength=1.4)
    plt.tight_layout()
    plt.savefig(pareto_png, dpi=300)
    plt.close()

    summary_rows = []
    for name, _, _ in runners:
        hist_df = results[name]["hist"]
        sub = df_fronts[df_fronts["algorithm"] == name]
        summary_rows.append(
            {
                "Algorithm": name,
                "Runtime_sec": round(results[name]["time"], 3),
                "Final_Best_Sharpe": round(float(hist_df["bestSharpe"].iloc[-1]), 6),
                "Final_Hypervolume": round(float(hist_df["hypervolume"].iloc[-1]), 6),
                "ND_Solutions": len(sub),
                "Min_Vol_pct": round(float(sub["portfolioVolatility"].min() * 100), 2),
                "Max_Return_pct": round(float(sub["expectedReturn"].max() * 100), 2),
            }
        )
    summary = pd.DataFrame(summary_rows)
    print("=== PERBANDINGAN PERFORMA 9 ALGORITMA METAHEURISTIK ===\n")
    print(summary.to_string(index=False))
    print("\nOutput tersimpan ke:")
    print(f"- {pareto_png}")
    print(f"- {conv_csv}")
    print(f"- {fronts_csv}")


if __name__ == "__main__":
    main()
