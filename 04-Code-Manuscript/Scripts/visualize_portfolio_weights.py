import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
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

from benchmark_30_runs import RUNNERS, load_state_pkl, save_state_pkl

PROJECT_ROOT = SCRIPT_DIR.parent
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


def _worker_extract_weights(task: tuple) -> dict:
    """Menjalankan 1 algoritma untuk 1 seed dan mengambil bobot portofolio Best Sharpe Ratio."""
    algo_name, seed, mu_bl_iv, Sigma_iv, r_f, ref_point, pop_size, n_gen = task
    fn, _ = RUNNERS[algo_name]
    W_nd, F_nd, _, _ = fn(
        mu_bl_iv,
        Sigma_iv,
        r_f,
        ref_point,
        pop_size=pop_size,
        n_gen=n_gen,
        seed=seed,
    )
    rets = -F_nd[:, 0]
    vols = np.sqrt(np.maximum(F_nd[:, 1], 1e-12))
    sharpes = (rets - r_f) / vols
    best_idx = int(np.argmax(sharpes))
    w_best = W_nd[best_idx]
    return {
        "algorithm": algo_name,
        "run": seed,
        "bestSharpe": float(sharpes[best_idx]),
        "weights": w_best,
    }


def plot_weights_boxplots(
    df_weights: pd.DataFrame,
    tickers: list[str],
    output_dir: str = str(FIGURES_DIR / "Portfolio Weights Distribution"),
) -> list[Path]:
    """Membuat 9 gambar boxplot terpisah (1 per algoritma) dalam satu folder dengan skala sumbu-Y seragam."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    algos = sorted(RUNNERS.keys())

    # Skala sumbu-Y seragam agar antar algoritma mudah dibandingkan secara visual
    global_max = float(df_weights[tickers].to_numpy(dtype=float).max() * 100.0)
    y_upper = max(60.0, np.ceil(global_max / 5.0) * 5.0)

    saved_paths: list[Path] = []
    for algo in algos:
        sub = df_weights[df_weights["algorithm"] == algo]
        data = [sub[t].to_numpy(dtype=float) * 100.0 for t in tickers]
        _, style = RUNNERS[algo]
        color = style["color"]

        fig, ax = plt.subplots(figsize=(11.0, 5.6), dpi=300)
        bp = ax.boxplot(
            data,
            patch_artist=True,
            showfliers=True,
            flierprops=dict(marker="o", markersize=4.5, alpha=0.55, markerfacecolor=color, markeredgecolor="black"),
            medianprops=dict(color="black", linewidth=2.0),
            whiskerprops=dict(color="#333333", linewidth=1.2),
            capprops=dict(color="#333333", linewidth=1.2),
        )
        for patch in bp["boxes"]:
            patch.set_facecolor(color)
            patch.set_alpha(0.70)
            patch.set_edgecolor("black")
            patch.set_linewidth(1.1)

        ax.set_xticks(range(1, len(tickers) + 1))
        ax.set_xticklabels(tickers, rotation=45, ha="right", fontsize=18)
        ax.set_ylabel("Portfolio Weight (%)", fontsize=22)
        ax.set_ylim(-2.0, y_upper)
        ax.tick_params(axis="y", labelsize=19)
        ax.grid(True, axis="y", linestyle=":", alpha=0.6)

        safe_name = algo.replace("/", "-")
        save_path = out_path / f"{safe_name}.png"
        plt.tight_layout()
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)
        saved_paths.append(save_path)

    return saved_paths


def plot_weights_heatmap(
    df_weights: pd.DataFrame,
    df_assets: pd.DataFrame,
    tickers: list[str],
    output_png: str = str(FIGURES_DIR / "Portfolio Weights Allocation Heatmap.png"),
) -> None:
    """Heatmap rata-rata bobot portofolio (%) per algoritma (30 runs) + SLSQP Exact Max-Sharpe."""
    Path(output_png).parent.mkdir(parents=True, exist_ok=True)
    algos = sorted(RUNNERS.keys())
    rows = []
    labels = []

    for algo in algos:
        sub = df_weights[df_weights["algorithm"] == algo]
        rows.append((sub[tickers].mean(axis=0) * 100.0).to_numpy(dtype=float))
        labels.append(algo)

    if "w_maxSharpe_pct" in df_assets.columns:
        slsqp_map = dict(zip(df_assets["lseTicker"], df_assets["w_maxSharpe_pct"]))
        rows.append(np.array([float(slsqp_map.get(t, 0.0)) for t in tickers]))
        labels.append("SLSQP")

    mat = np.vstack(rows)

    plt.figure(figsize=(20.5, 8.4), dpi=300)
    ax = plt.gca()
    im = ax.imshow(mat, aspect="auto", cmap="YlOrRd", vmin=0.0, vmax=max(45.0, float(np.max(mat))))

    ax.set_xticks(range(len(tickers)))
    ax.set_xticklabels(tickers, rotation=45, ha="right", fontsize=17)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=18)

    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = mat[i, j]
            txt_color = "white" if val >= 22.0 else "#111111"
            label_str = "0" if val < 0.05 else f"{val:.1f}"
            ax.text(j, i, label_str, ha="center", va="center", fontsize=19.5, color=txt_color)

    cbar = plt.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label("Mean Portfolio Weight (%)", fontsize=18)
    cbar.ax.tick_params(labelsize=16)

    plt.tight_layout()
    plt.savefig(output_png, dpi=300, bbox_inches="tight")
    plt.close()


def main():
    parser = argparse.ArgumentParser(description="Visualisasi sebaran bobot portofolio (30 runs) per algoritma.")
    parser.add_argument("--pkl-file", default=str(CACHE_DIR / "benchmark_30_runs_state.pkl"))
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    parser.add_argument("--plot-only", action="store_true", help="Plot langsung dari df_weights_sharpe di .pkl/CSV.")
    args = parser.parse_args()

    CSV_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    weights_csv = CSV_RESULTS_DIR / "benchmark_30_weights_sharpe.csv"
    summary_csv = CSV_RESULTS_DIR / "benchmark_30_weights_summary.csv"
    boxplot_dir = FIGURES_DIR / "Portfolio Weights Distribution"
    heatmap_png = FIGURES_DIR / "Portfolio Weights Allocation Heatmap.png"

    state = load_state_pkl(args.pkl_file)
    df_assets = state["df_assets"]
    mu_bl_iv = state["mu_bl_iv"]
    Sigma_iv = state["Sigma_iv"]
    ref_point = state["ref_point"]
    cfg = state["config"]
    tickers = df_assets["lseTicker"].tolist()

    if args.plot_only and "df_weights_sharpe" in state:
        df_weights = state["df_weights_sharpe"]
    else:
        tasks = []
        for algo_name in sorted(RUNNERS.keys()):
            for seed in range(1, cfg["n_runs"] + 1):
                tasks.append(
                    (
                        algo_name,
                        seed,
                        mu_bl_iv,
                        Sigma_iv,
                        cfg["r_f"],
                        ref_point,
                        cfg["pop_size"],
                        cfg["n_gen"],
                    )
                )

        print(f"Mengumpulkan bobot portofolio 30 run untuk {len(RUNNERS)} algoritma ({len(tasks)} runs)...")
        t0 = time.perf_counter()
        records = []
        done = 0
        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            futures = [executor.submit(_worker_extract_weights, t) for t in tasks]
            for fut in as_completed(futures):
                res = fut.result()
                row = {"algorithm": res["algorithm"], "run": res["run"], "bestSharpe": res["bestSharpe"]}
                for t_name, w_val in zip(tickers, res["weights"]):
                    row[t_name] = float(w_val)
                records.append(row)
                done += 1
                if done % 30 == 0 or done == len(tasks):
                    print(f"Progress: {done}/{len(tasks)} runs ({time.perf_counter() - t0:.1f}s)")

        df_weights = pd.DataFrame(records).sort_values(["algorithm", "run"]).reset_index(drop=True)
        df_weights.to_csv(weights_csv, index=False)

        # Ringkasan mean & std bobot (%) per algoritma
        summary_rows = []
        for algo in sorted(RUNNERS.keys()):
            sub = df_weights[df_weights["algorithm"] == algo]
            mean_w = sub[tickers].mean(axis=0) * 100.0
            std_w = sub[tickers].std(axis=0, ddof=1) * 100.0
            top3 = mean_w.sort_values(ascending=False).head(3)
            summary_rows.append(
                {
                    "Algorithm": algo,
                    "Active_Assets_gt1pct": int((mean_w >= 1.0).sum()),
                    "Top1": f"{top3.index[0]} ({top3.iloc[0]:.2f}% ± {std_w[top3.index[0]]:.2f}%)",
                    "Top2": f"{top3.index[1]} ({top3.iloc[1]:.2f}% ± {std_w[top3.index[1]]:.2f}%)",
                    "Top3": f"{top3.index[2]} ({top3.iloc[2]:.2f}% ± {std_w[top3.index[2]]:.2f}%)",
                }
            )
        df_w_summary = pd.DataFrame(summary_rows)
        df_w_summary.to_csv(summary_csv, index=False)

        # Simpan ke .pkl agar tidak perlu running ulang
        state["df_weights_sharpe"] = df_weights
        state["df_weights_summary"] = df_w_summary
        save_state_pkl(args.pkl_file, state)

    saved_boxplots = plot_weights_boxplots(df_weights, tickers, output_dir=str(boxplot_dir))
    plot_weights_heatmap(df_weights, df_assets, tickers, output_png=str(heatmap_png))

    print("\n=== RINGKASAN ALOKASI BOBOT PORTOFOLIO BEST-SHARPE (30 RUNS) ===\n")
    print(state["df_weights_summary"].to_string(index=False))
    print("\nOutput tersimpan ke:")
    print(f"- {boxplot_dir} ({len(saved_boxplots)} gambar)")
    print(f"- {heatmap_png}")
    print(f"- {weights_csv}")
    print(f"- {summary_csv}")
    print(f"- {args.pkl_file} (diperbarui)")


if __name__ == "__main__":
    main()
