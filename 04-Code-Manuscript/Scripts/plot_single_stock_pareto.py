import argparse
import os
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bl_iv_portfolio_optimization import build_iv_covariance

PROJECT_ROOT = SCRIPT_DIR.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


def generate_random_portfolios(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float = 0.04,
    n_portfolios: int = 50_000,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Menghasilkan n_portfolios portofolio acak pada simpleks W (sum w_i = 1, w_i >= 0)."""
    rng = np.random.default_rng(seed)
    n_assets = len(mu)

    # Campuran parameter Dirichlet agar sebaran portofolio acak mencakup area tengah hingga tepi simpleks
    n1 = int(n_portfolios * 0.4)
    n2 = int(n_portfolios * 0.3)
    n3 = n_portfolios - n1 - n2

    W = np.vstack(
        [
            rng.dirichlet(np.full(n_assets, 1.0), size=n1),
            rng.dirichlet(np.full(n_assets, 0.25), size=n2),
            rng.dirichlet(np.full(n_assets, 0.08), size=n3),
        ]
    )

    rets_pct = (W @ mu) * 100.0
    vars_ = np.einsum("bi,ij,bj->b", W, Sigma, W)
    vols_pct = np.sqrt(np.maximum(vars_, 0.0)) * 100.0
    sharpes = ((W @ mu) - r_f) / np.maximum(np.sqrt(np.maximum(vars_, 0.0)), 1e-12)
    return vols_pct, rets_pct, sharpes


def compute_pareto_ranks(df: pd.DataFrame, risk_col: str, ret_col: str) -> np.ndarray:
    """Menghitung Pareto Rank (1, 2, 3, ...) via non-dominated sorting: min risk, max return."""
    n = len(df)
    risks = df[risk_col].to_numpy(dtype=float)
    rets = df[ret_col].to_numpy(dtype=float)

    ranks = np.zeros(n, dtype=int)
    remaining = set(range(n))
    current_rank = 1

    while remaining:
        front = []
        for i in remaining:
            dominated = False
            for j in remaining:
                if i == j:
                    continue
                # j mendominasi i jika risk_j <= risk_i dan ret_j >= ret_i (minimal satu strict)
                if (risks[j] <= risks[i] and rets[j] >= rets[i]) and (
                    risks[j] < risks[i] or rets[j] > rets[i]
                ):
                    dominated = True
                    break
            if not dominated:
                front.append(i)

        for idx in front:
            ranks[idx] = current_rank
            remaining.remove(idx)
        current_rank += 1

    return ranks


def plot_single_stock_pareto(
    assets_csv: str = str(CSV_DATA_DIR / "ftse100_bl_iv_assets.csv"),
    pareto_csv: str = str(CSV_DATA_DIR / "ftse100_slsqp_pareto_front.csv"),
    output_png: str = str(FIGURES_DIR / "Single Stock Pareto Frontier.png"),
    output_csv: str = str(CSV_RESULTS_DIR / "single_stock_pareto_ranks.csv"),
    sigma_cache: str = str(CACHE_DIR / "ftse100_sigma_iv.npy"),
    show_portfolio_front: bool = True,
    n_random: int = 50_000,
    r_f: float = 0.04,
    period: str = "1y",
    seed: int = 42,
):
    Path(output_png).parent.mkdir(parents=True, exist_ok=True)
    Path(output_csv).parent.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(assets_csv)
    df["paretoRank"] = compute_pareto_ranks(df, risk_col="sigma_IV_pct", ret_col="mu_BL_IV_pct")
    df_sorted = df.sort_values(["paretoRank", "sigma_IV_pct", "mu_BL_IV_pct"]).reset_index(drop=True)
    df_sorted.to_csv(output_csv, index=False)

    # Bangun Sigma_IV dan mu_BL_IV untuk 50.000 random portfolios
    query_tickers = df["queryTicker"].tolist()
    sigma_iv = df["sigma_IV"].to_numpy(dtype=float)
    mu_bl_iv = (df["mu_BL_IV_pct"] / 100.0).to_numpy(dtype=float)
    if os.path.exists(sigma_cache):
        Sigma_iv = np.load(sigma_cache)
    else:
        _, Sigma_iv = build_iv_covariance(query_tickers, sigma_iv, period=period)
        Path(sigma_cache).parent.mkdir(parents=True, exist_ok=True)
        np.save(sigma_cache, Sigma_iv)
    rand_vols, rand_rets, rand_sharpes = generate_random_portfolios(
        mu_bl_iv, Sigma_iv, r_f=r_f, n_portfolios=n_random, seed=seed
    )

    plt.figure(figsize=(12.5, 7.8), dpi=300)
    ax = plt.gca()

    # Plot 50.000 random portfolios dengan scatterplot (diwarnai berdasarkan Sharpe Ratio)
    sc_rand = ax.scatter(
        rand_vols,
        rand_rets,
        c=rand_sharpes,
        cmap="YlGnBu",
        s=5,
        alpha=0.35,
        edgecolors="none",
        rasterized=True,
        label=f"{n_random:,} Random Portfolios",
        zorder=1,
    )
    cbar = plt.colorbar(sc_rand, ax=ax, pad=0.02)
    cbar.set_label("Sharpe Ratio (Random Portfolios)", fontsize=22)
    cbar.ax.tick_params(labelsize=22)

    # Plot BL-IV Portfolio Pareto Front sebagai pembanding jika tersedia
    if show_portfolio_front:
        try:
            df_pf = pd.read_csv(pareto_csv)
            ax.plot(
                df_pf["portfolioVolatility"] * 100.0,
                df_pf["expectedReturn"] * 100.0,
                linestyle="--",
                linewidth=2.6,
                color="#d62728",
                alpha=0.95,
                label="BSL Portfolio Pareto Front",
                zorder=2,
            )
        except FileNotFoundError:
            pass

    rank_specs = [
        (1, "*", 420, "#ffd700", "Pareto Rank 1"),
        (2, "s", 130, "#ff7f0e", "Pareto Rank 2"),
        (3, "^", 95, "#2ca02c", "Pareto Rank 3"),
    ]

    for rank, marker, size, color, label in rank_specs:
        sub = df_sorted[df_sorted["paretoRank"] == rank]
        if sub.empty:
            continue
        ax.scatter(
            sub["sigma_IV_pct"],
            sub["mu_BL_IV_pct"],
            s=size,
            color=color,
            marker=marker,
            edgecolors="black",
            linewidths=1.8,
            label=label,
            zorder=4,
        )

    other_sub = df_sorted[df_sorted["paretoRank"] >= 4]
    if not other_sub.empty:
        ax.scatter(
            other_sub["sigma_IV_pct"],
            other_sub["mu_BL_IV_pct"],
            s=65,
            color="#9467bd",
            marker="o",
            edgecolors="black",
            linewidths=1.8,
            label="Other Pareto Rank",
            zorder=4,
        )

    # Tambahkan label ticker dengan offset ringan agar mudah dibaca
    for row_idx, row in df_sorted.iterrows():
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
            zorder=5,
        )

    ax.set_xlabel(r"Implied Volatility Risk $\sigma$ (%)", fontsize=26)
    ax.set_ylabel(r"Expected Return $\mu_{BSL}$ (%)", fontsize=26)
    ax.tick_params(axis="both", which="major", labelsize=24)
    ax.grid(True, linestyle=":", alpha=0.55)
    ax.legend(loc="upper left", frameon=True, fontsize=19, handletextpad=0.4, borderpad=0.35)
    plt.tight_layout()
    plt.savefig(output_png, dpi=300)
    plt.close()

    print("=== PARETO RANK SINGLE STOCK FTSE 100 ===\n")
    cols = ["paretoRank", "lseTicker", "queryTicker", "company", "sigma_IV_pct", "mu_BL_IV_pct"]
    print(df_sorted[cols].to_string(index=False))
    print(
        f"\nRandom Portfolios ({n_random:,}): "
        f"Vol=[{rand_vols.min():.2f}%, {rand_vols.max():.2f}%], "
        f"Return=[{rand_rets.min():.2f}%, {rand_rets.max():.2f}%], "
        f"Max Sharpe={rand_sharpes.max():.4f}"
    )
    print(f"Grafik disimpan ke: {output_png}")
    print(f"Tabel ranking disimpan ke: {output_csv}")


def main():
    parser = argparse.ArgumentParser(
        description="Visualisasi Risk vs Return Single Stock FTSE 100 + 50.000 Random Portfolios."
    )
    parser.add_argument("--assets-csv", default=str(CSV_DATA_DIR / "ftse100_bl_iv_assets.csv"))
    parser.add_argument("--pareto-csv", default=str(CSV_DATA_DIR / "ftse100_slsqp_pareto_front.csv"))
    parser.add_argument("--output-png", default=str(FIGURES_DIR / "Single Stock Pareto Frontier.png"))
    parser.add_argument("--output-csv", default=str(CSV_RESULTS_DIR / "single_stock_pareto_ranks.csv"))
    parser.add_argument("--sigma-cache", default=str(CACHE_DIR / "ftse100_sigma_iv.npy"))
    parser.add_argument("--n-random", type=int, default=50_000)
    parser.add_argument("--r-f", type=float, default=0.04)
    parser.add_argument("--period", default="1y")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-portfolio-front", action="store_true")
    args = parser.parse_args()

    plot_single_stock_pareto(
        assets_csv=args.assets_csv,
        pareto_csv=args.pareto_csv,
        output_png=args.output_png,
        output_csv=args.output_csv,
        sigma_cache=args.sigma_cache,
        show_portfolio_front=not args.no_portfolio_front,
        n_random=args.n_random,
        r_f=args.r_f,
        period=args.period,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
