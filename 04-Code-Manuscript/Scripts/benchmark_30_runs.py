import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
from pathlib import Path
import pickle
import sys
import time
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, wilcoxon

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bl_iv_portfolio_optimization import build_iv_covariance
from compare_metaheuristics import (
    run_mobco,
    run_mobpbo,
    run_mocco,
    run_mocgo,
    run_modra,
    run_moead,
    run_moeco,
    run_mopso,
    run_nsga2,
)

PROJECT_ROOT = SCRIPT_DIR.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


RUNNERS = {
    "NSGA-II": (run_nsga2, {"color": "#1f77b4", "linestyle": "-", "marker": "o", "markersize": 10.5}),
    "MOEA/D": (run_moead, {"color": "#e377c2", "linestyle": "-", "marker": "^", "markersize": 11.0}),
    "MO-BPBO": (run_mobpbo, {"color": "#d62728", "linestyle": "-", "marker": "*", "markersize": 18.0, "mew": 1.3, "zorder": 6}),
    "MO-CCO": (run_mocco, {"color": "#9467bd", "linestyle": "-", "marker": "s", "markersize": 10.0}),
    "MO-BCO": (run_mobco, {"color": "#ff7f0e", "linestyle": "-", "marker": "P", "markersize": 11.0}),
    "MO-DRA": (run_modra, {"color": "#8c564b", "linestyle": "-", "marker": "v", "markersize": 10.5}),
    "MO-CGO": (run_mocgo, {"color": "#17becf", "linestyle": "-", "marker": "D", "markersize": 9.5}),
    "MO-ECO": (run_moeco, {"color": "#bcbd22", "linestyle": "-", "marker": "h", "markersize": 11.0}),
    "MOPSO": (run_mopso, {"color": "#008080", "linestyle": "-", "marker": "<", "markersize": 10.5}),
}


def plot_30_convergence(
    df_hist: pd.DataFrame,
    output_dir: str = str(FIGURES_DIR / "Benchmark 30 Runs Convergence"),
) -> tuple[Path, Path]:
    """Plot rata-rata convergence curve (30 runs) sebagai 2 gambar terpisah (Sharpe Ratio & Hypervolume)."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    max_gen = int(df_hist["generation"].max())
    step = 20 if max_gen <= 200 else max(20, int(round((max_gen / 8.0) / 10.0) * 10))
    scale = step / 20.0

    marker_offsets = {
        "MO-BCO": int(round(2 * scale)),
        "MO-BPBO": int(round(10 * scale)),
        "MO-CCO": int(round(4 * scale)),
        "MO-CGO": int(round(6 * scale)),
        "MO-DRA": int(round(8 * scale)),
        "MO-ECO": int(round(12 * scale)),
        "MOEA/D": int(round(14 * scale)),
        "MOPSO": int(round(16 * scale)),
        "NSGA-II": int(round(18 * scale)),
    }

    specs = [
        ("bestSharpe", "Best Sharpe Ratio", out_path / "Convergence Best Sharpe Ratio.png"),
        ("hypervolume", "Hypervolume (HV)", out_path / "Convergence Hypervolume.png"),
    ]

    for col, ylabel, save_path in specs:
        fig, ax = plt.subplots(figsize=(8.4, 6.2), dpi=300)
        for algo_name in sorted(RUNNERS.keys()):
            _, style = RUNNERS[algo_name]
            sub_h = df_hist[df_hist["algorithm"] == algo_name]
            agg = (
                sub_h.groupby("generation")[col]
                .mean()
                .reset_index()
                .sort_values("generation")
            )
            gens = agg["generation"].to_numpy()
            offset = marker_offsets.get(algo_name, 0)
            mark_idx = [i for i, g in enumerate(gens) if (g - offset) >= 0 and (g - offset) % step == 0]

            is_proposed = algo_name == "MO-BPBO"
            ax.plot(
                gens,
                agg[col],
                label=algo_name,
                color=style["color"],
                linestyle="-" if is_proposed else "--",
                linewidth=2.4 if is_proposed else 1.0,
                alpha=1.0 if is_proposed else 0.8,
                marker=style["marker"],
                markersize=style["markersize"],
                markevery=mark_idx,
                markeredgecolor="black",
                markeredgewidth=style.get("mew", 1.1),
                zorder=style.get("zorder", 3),
            )

        ax.set_xlabel("Generation", fontsize=22)
        ax.set_ylabel(ylabel, fontsize=22)
        ax.tick_params(axis="both", which="major", labelsize=19)
        ax.grid(True, linestyle=":", alpha=0.6)
        ax.legend(loc="lower right", frameon=True, fontsize=14.5, ncol=3, columnspacing=0.6, handletextpad=0.3, handlelength=1.4)
        plt.tight_layout()
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    return specs[0][2], specs[1][2]


def compute_igd(F_nd: np.ndarray, ref_front: np.ndarray) -> float:
    """Inverted Generational Distance (IGD) terhadap SLSQP exact Pareto front (normalized)."""
    if len(F_nd) == 0 or len(ref_front) == 0:
        return float("nan")
    f_min = np.min(ref_front, axis=0)
    f_max = np.max(ref_front, axis=0)
    span = np.maximum(f_max - f_min, 1e-12)
    A = (F_nd - f_min) / span
    R = (ref_front - f_min) / span
    dists = np.linalg.norm(R[:, None, :] - A[None, :, :], axis=2)
    return float(np.mean(np.min(dists, axis=1)))


def compute_spacing(F_nd: np.ndarray) -> float:
    """Schott's Spacing (SP) metric pada objective space."""
    if len(F_nd) <= 2:
        return 0.0
    dists = np.linalg.norm(F_nd[:, None, :] - F_nd[None, :, :], axis=2)
    np.fill_diagonal(dists, np.inf)
    d_min = np.min(dists, axis=1)
    return float(np.sqrt(np.mean((d_min - np.mean(d_min)) ** 2)))


def _worker_single_run(task: tuple) -> dict:
    """Menjalankan 1 algoritma untuk 1 seed, sekaligus menyimpan bobot portofolio Best-Sharpe."""
    algo_name, seed, mu_bl_iv, Sigma_iv, r_f, ref_point, pop_size, n_gen, ref_front = task
    fn, _ = RUNNERS[algo_name]
    W_nd, F_nd, hist_df, elapsed = fn(
        mu_bl_iv,
        Sigma_iv,
        r_f,
        ref_point,
        pop_size=pop_size,
        n_gen=n_gen,
        seed=seed,
    )
    hist_df = hist_df.copy()
    hist_df["run"] = seed

    rets = -F_nd[:, 0]
    vols = np.sqrt(np.maximum(F_nd[:, 1], 1e-12))
    sharpes = (rets - r_f) / vols
    best_idx = int(np.argmax(sharpes))
    w_best = W_nd[best_idx]

    return {
        "algorithm": algo_name,
        "run": seed,
        "final_SR": float(hist_df["bestSharpe"].iloc[-1]),
        "final_HV": float(hist_df["hypervolume"].iloc[-1]),
        "IGD": compute_igd(F_nd, ref_front),
        "Spacing": compute_spacing(F_nd),
        "runtime_sec": float(elapsed),
        "nd_solutions": int(len(F_nd)),
        "bestSharpe_nd": float(sharpes[best_idx]),
        "w_best": w_best,
        "hist": hist_df,
    }


def compute_stat_summary(df_runs: pd.DataFrame) -> pd.DataFrame:
    """Menghitung Max, Min, Mean, Median, Std, IQR untuk tiap algoritma & metrik."""
    metrics = ["final_SR", "final_HV", "IGD", "Spacing", "runtime_sec"]
    rows = []
    for algo in RUNNERS.keys():
        sub = df_runs[df_runs["algorithm"] == algo]
        row = {"Algorithm": algo}
        for m in metrics:
            vals = sub[m].dropna().to_numpy(dtype=float)
            row[f"{m}_Max"] = float(np.max(vals))
            row[f"{m}_Min"] = float(np.min(vals))
            row[f"{m}_Mean"] = float(np.mean(vals))
            row[f"{m}_Median"] = float(np.median(vals))
            row[f"{m}_Std"] = float(np.std(vals, ddof=1))
            row[f"{m}_IQR"] = float(np.percentile(vals, 75) - np.percentile(vals, 25))
        rows.append(row)
    return pd.DataFrame(rows)


def pairwise_wilcoxon_and_ranks(
    df_runs: pd.DataFrame,
    metric: str,
    higher_is_better: bool = True,
    alpha: float = 0.05,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Uji Wilcoxon Signed-Rank berpasangan + ranking dengan tie jika p >= alpha."""
    algos = list(RUNNERS.keys())
    pivot = df_runs.pivot(index="run", columns="algorithm", values=metric)[algos]

    # Friedman test across all 10 algorithms
    friedman_stat, friedman_p = friedmanchisquare(*[pivot[a].to_numpy() for a in algos])

    # Pairwise Wilcoxon signed-rank test (all 45 pairs)
    pair_rows = []
    p_matrix = pd.DataFrame(1.0, index=algos, columns=algos)

    for i in range(len(algos)):
        for j in range(i + 1, len(algos)):
            a1, a2 = algos[i], algos[j]
            x = pivot[a1].to_numpy()
            y = pivot[a2].to_numpy()
            diff = x - y
            if np.allclose(diff, 0.0):
                stat, p_val = 0.0, 1.0
            else:
                stat, p_val = wilcoxon(x, y, zero_method="wilcox")

            p_matrix.loc[a1, a2] = p_val
            p_matrix.loc[a2, a1] = p_val

            m1, m2 = float(np.mean(x)), float(np.mean(y))
            if p_val >= alpha:
                sig = "Tie (=)"
            elif (higher_is_better and m1 > m2) or (not higher_is_better and m1 < m2):
                sig = f"{a1} > {a2} (+)"
            else:
                sig = f"{a2} > {a1} (-)"

            pair_rows.append(
                {
                    "Metric": metric,
                    "Algo_A": a1,
                    "Algo_B": a2,
                    "Mean_A": round(m1, 6),
                    "Mean_B": round(m2, 6),
                    "Wilcoxon_Stat": round(float(stat), 4),
                    "p_value": float(p_val),
                    "Significant_0.05": p_val < alpha,
                    "Result": sig,
                    "Friedman_p": float(friedman_p),
                }
            )

    # Ranking: urutkan berdasarkan Mean, lalu kelompokkan (tie) jika tidak signifikan (p >= alpha)
    means = pivot.mean(axis=0)
    ordered = means.sort_values(ascending=not higher_is_better).index.tolist()

    # Bentuk grup non-signifikan berurutan (clique/tie chaining dengan leader grup)
    groups = []
    current_group = [ordered[0]]
    for algo in ordered[1:]:
        # Jika tidak signifikan berbeda dengan semua anggota grup saat ini -> satu grup (rank sama)
        if all(p_matrix.loc[algo, g] >= alpha for g in current_group):
            current_group.append(algo)
        else:
            groups.append(current_group)
            current_group = [algo]
    groups.append(current_group)

    rank_rows = []
    pos = 1
    for grp in groups:
        avg_rank = (pos + (pos + len(grp) - 1)) / 2.0
        for algo in grp:
            rank_rows.append(
                {
                    "Metric": metric,
                    "Algorithm": algo,
                    "Mean": round(float(means[algo]), 6),
                    "Median": round(float(pivot[algo].median()), 6),
                    "Std": round(float(pivot[algo].std(ddof=1)), 6),
                    "Rank": avg_rank,
                }
            )
        pos += len(grp)

    return pd.DataFrame(pair_rows), pd.DataFrame(rank_rows)


def save_state_pkl(pkl_path: str, state: dict) -> None:
    """Menyimpan seluruh variabel hasil benchmark ke file .pkl."""
    with open(pkl_path, "wb") as f:
        pickle.dump(state, f, protocol=pickle.HIGHEST_PROTOCOL)


def load_state_pkl(pkl_path: str) -> dict:
    """Memuat seluruh variabel hasil benchmark dari file .pkl."""
    with open(pkl_path, "rb") as f:
        return pickle.load(f)


def main():
    parser = argparse.ArgumentParser(description="Benchmark 30x run untuk 9 algoritma (Scopus Q1).")
    parser.add_argument("--assets-csv", default=str(CSV_DATA_DIR / "ftse100_bl_iv_assets.csv"))
    parser.add_argument("--pareto-csv", default=str(CSV_DATA_DIR / "ftse100_slsqp_pareto_front.csv"))
    parser.add_argument("--sigma-cache", default=str(CACHE_DIR / "ftse100_sigma_iv.npy"))
    parser.add_argument(
        "--pkl-file",
        default=str(CACHE_DIR / "benchmark_30_runs_state.pkl"),
        help="Path file .pkl untuk save/load semua variabel.",
    )
    parser.add_argument("--r-f", type=float, default=0.04)
    parser.add_argument("--pop-size", type=int, default=100)
    parser.add_argument("--n-gen", type=int, default=1000)
    parser.add_argument("--n-runs", type=int, default=30)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    parser.add_argument("--recompute-only", action="store_true", help="Hitung ulang statistik & plot dari CSV raw yang ada.")
    parser.add_argument("--load-pkl", action="store_true", help="Muat semua variabel langsung dari .pkl tanpa menjalankan ulang.")
    args = parser.parse_args()

    CSV_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    conv_dir = FIGURES_DIR / "Benchmark 30 Runs Convergence"
    runs_raw_csv = CSV_RESULTS_DIR / "benchmark_30_runs_raw.csv"
    conv_raw_csv = CSV_RESULTS_DIR / "benchmark_30_convergence_raw.csv"
    stats_csv = CSV_RESULTS_DIR / "benchmark_30_summary_stats.csv"
    tests_csv = CSV_RESULTS_DIR / "benchmark_30_statistical_tests.csv"
    ranks_csv = CSV_RESULTS_DIR / "benchmark_30_ranks.csv"

    if args.load_pkl:
        if not os.path.exists(args.pkl_file):
            raise FileNotFoundError(f"File {args.pkl_file} tidak ditemukan. Jalankan tanpa --load-pkl terlebih dahulu.")
        state = load_state_pkl(args.pkl_file)
        df_runs = state["df_runs"]
        df_hist = state["df_hist"]
        df_stats = state["df_stats"]
        df_pairs = state["df_pairs"]
        df_ranks = state["df_ranks"]
        print(f"Berhasil load semua variabel dari {args.pkl_file} ({len(state)} keys: {list(state.keys())})")
        sr_png, hv_png = plot_30_convergence(df_hist, output_dir=str(conv_dir))
        print(f"Grafik diperbarui dari .pkl:\n- {sr_png}\n- {hv_png}")
        print("\n=== RANKING PER METRIK (LOADED FROM PKL) ===")
        for m_label in ["final_SR", "final_HV", "IGD", "runtime_sec"]:
            print(f"\n--- {m_label} ---")
            print(df_ranks[df_ranks["Metric"] == m_label][["Algorithm", "Mean", "Median", "Std", "Rank"]].to_string(index=False))
        return

    df_assets = pd.read_csv(args.assets_csv)
    query_tickers = df_assets["queryTicker"].tolist()
    sigma_iv = df_assets["sigma_IV"].to_numpy(dtype=float)
    mu_bl_iv = (df_assets["mu_BL_IV_pct"] / 100.0).to_numpy(dtype=float)

    if os.path.exists(args.sigma_cache):
        Sigma_iv = np.load(args.sigma_cache)
    else:
        _, Sigma_iv = build_iv_covariance(query_tickers, sigma_iv, period="1y")
        np.save(args.sigma_cache, Sigma_iv)

    df_slsqp = pd.read_csv(args.pareto_csv)
    ref_front = np.column_stack(
        [
            -df_slsqp["expectedReturn"].to_numpy(dtype=float),
            df_slsqp["portfolioVariance"].to_numpy(dtype=float),
        ]
    )

    ref_point = np.array(
        [
            float(-np.min(mu_bl_iv) + 0.01),
            float(np.max(np.diag(Sigma_iv)) + 0.02),
        ]
    )

    if args.recompute_only:
        allowed = set(RUNNERS.keys())
        df_runs = pd.read_csv(runs_raw_csv)
        df_hist = pd.read_csv(conv_raw_csv)
        df_runs = df_runs[df_runs["algorithm"].isin(allowed)].reset_index(drop=True)
        df_hist = df_hist[df_hist["algorithm"].isin(allowed)].reset_index(drop=True)
        df_runs.to_csv(runs_raw_csv, index=False)
        df_hist.to_csv(conv_raw_csv, index=False)
    else:

        tasks = []
        for algo_name in RUNNERS.keys():
            for seed in range(1, args.n_runs + 1):
                tasks.append(
                    (
                        algo_name,
                        seed,
                        mu_bl_iv,
                        Sigma_iv,
                        args.r_f,
                        ref_point,
                        args.pop_size,
                        args.n_gen,
                        ref_front,
                    )
                )

        print(f"Menjalankan {len(tasks)} total runs ({len(RUNNERS)} algoritma x {args.n_runs} runs) dengan {args.workers} workers...")
        t_start = time.perf_counter()

        run_records = []
        weight_records = []
        hist_frames = []
        completed = 0
        tickers = df_assets["lseTicker"].tolist()

        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            futures = [executor.submit(_worker_single_run, t) for t in tasks]
            for fut in as_completed(futures):
                res = fut.result()
                hist_frames.append(res.pop("hist"))
                w_best = res.pop("w_best")
                best_sr_nd = res.pop("bestSharpe_nd")
                w_row = {"algorithm": res["algorithm"], "run": res["run"], "bestSharpe": best_sr_nd}
                for t_name, w_val in zip(tickers, w_best):
                    w_row[t_name] = float(w_val)
                weight_records.append(w_row)
                run_records.append(res)
                completed += 1
                if completed % 30 == 0 or completed == len(tasks):
                    print(f"Progress: {completed}/{len(tasks)} runs selesai ({time.perf_counter() - t_start:.1f}s)")

        df_runs = pd.DataFrame(run_records).sort_values(["algorithm", "run"]).reset_index(drop=True)
        df_hist = pd.concat(hist_frames, ignore_index=True)
        df_weights = pd.DataFrame(weight_records).sort_values(["algorithm", "run"]).reset_index(drop=True)

        df_runs.to_csv(runs_raw_csv, index=False)
        df_hist.to_csv(conv_raw_csv, index=False)
        df_weights.to_csv(CSV_RESULTS_DIR / "benchmark_30_weights_sharpe.csv", index=False)

        w_summary_rows = []
        for algo in sorted(RUNNERS.keys()):
            sub = df_weights[df_weights["algorithm"] == algo]
            mean_w = sub[tickers].mean(axis=0) * 100.0
            std_w = sub[tickers].std(axis=0, ddof=1) * 100.0
            top3 = mean_w.sort_values(ascending=False).head(3)
            w_summary_rows.append(
                {
                    "Algorithm": algo,
                    "Active_Assets_gt1pct": int((mean_w >= 1.0).sum()),
                    "Top1": f"{top3.index[0]} ({top3.iloc[0]:.2f}% ± {std_w[top3.index[0]]:.2f}%)",
                    "Top2": f"{top3.index[1]} ({top3.iloc[1]:.2f}% ± {std_w[top3.index[1]]:.2f}%)",
                    "Top3": f"{top3.index[2]} ({top3.iloc[2]:.2f}% ± {std_w[top3.index[2]]:.2f}%)",
                }
            )
        df_w_summary = pd.DataFrame(w_summary_rows)
        df_w_summary.to_csv(CSV_RESULTS_DIR / "benchmark_30_weights_summary.csv", index=False)

    # 1. Plot Rata-rata Convergence Curve (30 runs) -> 2 gambar terpisah
    sr_png, hv_png = plot_30_convergence(df_hist, output_dir=str(conv_dir))

    # 2. Summary Statistics DataFrame
    df_stats = compute_stat_summary(df_runs)
    df_stats.to_csv(stats_csv, index=False)

    # 3. Pairwise Wilcoxon Tests & Tie-Aware Ranks
    pair_sr, rank_sr = pairwise_wilcoxon_and_ranks(df_runs, "final_SR", higher_is_better=True)
    pair_hv, rank_hv = pairwise_wilcoxon_and_ranks(df_runs, "final_HV", higher_is_better=True)
    pair_igd, rank_igd = pairwise_wilcoxon_and_ranks(df_runs, "IGD", higher_is_better=False)
    pair_rt, rank_rt = pairwise_wilcoxon_and_ranks(df_runs, "runtime_sec", higher_is_better=False)

    df_pairs = pd.concat([pair_sr, pair_hv, pair_igd, pair_rt], ignore_index=True)
    df_ranks = pd.concat([rank_sr, rank_hv, rank_igd, rank_rt], ignore_index=True)

    df_pairs.to_csv(tests_csv, index=False)
    df_ranks.to_csv(ranks_csv, index=False)

    # 4. Simpan semua variabel ke file .pkl
    state = {
        "config": {
            "r_f": args.r_f,
            "pop_size": args.pop_size,
            "n_gen": args.n_gen,
            "n_runs": args.n_runs,
            "algorithms": list(RUNNERS.keys()),
        },
        "df_assets": df_assets,
        "mu_bl_iv": mu_bl_iv,
        "Sigma_iv": Sigma_iv,
        "ref_front": ref_front,
        "ref_point": ref_point,
        "df_runs": df_runs,
        "df_hist": df_hist,
        "df_stats": df_stats,
        "df_pairs": df_pairs,
        "df_ranks": df_ranks,
    }
    if not args.recompute_only:
        state["df_weights_sharpe"] = df_weights
        state["df_weights_summary"] = df_w_summary
    save_state_pkl(args.pkl_file, state)

    print("\n=== RANKING PER METRIK (TIE JIKA WILCOXON p >= 0.05) ===")
    for m_label in ["final_SR", "final_HV", "IGD", "runtime_sec"]:
        print(f"\n--- {m_label} ---")
        print(df_ranks[df_ranks["Metric"] == m_label][["Algorithm", "Mean", "Median", "Std", "Rank"]].to_string(index=False))

    print("\nOutput tersimpan ke:")
    print(f"- {args.pkl_file}")
    print(f"- {sr_png}")
    print(f"- {hv_png}")
    print(f"- {stats_csv}")
    print(f"- {tests_csv}")
    print(f"- {ranks_csv}")
    print(f"- {runs_raw_csv}")
    print(f"- {conv_raw_csv}")


if __name__ == "__main__":
    main()
