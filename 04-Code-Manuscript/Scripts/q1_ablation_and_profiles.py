import argparse
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from benchmark_30_runs import load_state_pkl
from bl_iv_portfolio_optimization import black_litterman_iv
from compare_metaheuristics import run_mobpbo
from plot_single_stock_pareto import compute_pareto_ranks, generate_random_portfolios

PROJECT_ROOT = SCRIPT_DIR.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


def fetch_hist_prices(
    query_tickers: list[str],
    lse_tickers: list[str],
    cache_csv: Path,
    period: str = "1y",
) -> pd.DataFrame:
    """Mengambil harga penutupan harian historis untuk membangun MV-Hist dan BL-Hist."""
    if cache_csv.exists():
        df = pd.read_csv(cache_csv, index_col=0, parse_dates=True)
        if len(df) > 20 and all(t in df.columns for t in query_tickers):
            return df

    import yfinance as yf

    lse_map = dict(zip(query_tickers, lse_tickers))
    raw = yf.download(query_tickers, period=period, auto_adjust=True, progress=False)["Close"]
    if isinstance(raw, pd.Series):
        raw = raw.to_frame()
    raw.index = pd.to_datetime(raw.index).tz_localize(None).normalize()

    for sym in query_tickers:
        if sym not in raw.columns or raw[sym].dropna().empty:
            for cand in [sym, lse_map.get(sym, "")]:
                if not cand:
                    continue
                hist = yf.Ticker(cand).history(period=period, auto_adjust=True)
                if not hist.empty and "Close" in hist.columns:
                    s = hist["Close"].copy()
                    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
                    raw[sym] = s.reindex(raw.index)
                    break

    df = raw[query_tickers].dropna(how="all").ffill().bfill().dropna()
    cache_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache_csv)
    return df


def portfolio_risk_metrics(
    w: np.ndarray,
    mu: np.ndarray,
    Sigma: np.ndarray,
    daily_returns: pd.DataFrame,
    r_f: float = 0.04,
) -> dict:
    """Menghitung metrik return, risiko, diversifikasi (HHI, N_eff, Entropy), serta VaR/CVaR 95%."""
    w = np.asarray(w, dtype=float)
    w = w / np.sum(w)
    ret_ann = float(w @ mu)
    vol_ann = float(np.sqrt(max(float(w @ Sigma @ w), 1e-12)))
    sharpe = (ret_ann - r_f) / vol_ann

    hhi = float(np.sum(w**2))
    n_eff = 1.0 / max(hhi, 1e-12)
    w_pos = w[w > 1e-12]
    entropy = float(-np.sum(w_pos * np.log(w_pos)))
    active_1pct = int(np.sum(w >= 0.01))

    # Parametric 1-day VaR & CVaR (95%) dari model (mu, Sigma)
    mu_d = ret_ann / 252.0
    sig_d = vol_ann / np.sqrt(252.0)
    z95 = float(norm.ppf(0.95))
    var95_param = -(mu_d - z95 * sig_d)
    cvar95_param = -(mu_d - sig_d * float(norm.pdf(z95)) / 0.05)

    # Historical 1-day VaR & CVaR (95%) dari return harian empiris
    p_ret = daily_returns.to_numpy(dtype=float) @ w
    q5 = float(np.percentile(p_ret, 5))
    var95_hist = -q5
    cvar95_hist = -float(np.mean(p_ret[p_ret <= q5]))

    return {
        "Expected_Return_pct": round(ret_ann * 100.0, 2),
        "Volatility_pct": round(vol_ann * 100.0, 2),
        "Sharpe_Ratio": round(sharpe, 6),
        "Active_Assets_gt1pct": active_1pct,
        "HHI": round(hhi, 6),
        "Effective_N": round(n_eff, 2),
        "Shannon_Entropy": round(entropy, 6),
        "VaR_95_Param_pct": round(var95_param * 100.0, 2),
        "CVaR_95_Param_pct": round(cvar95_param * 100.0, 2),
        "VaR_95_Hist_pct": round(var95_hist * 100.0, 2),
        "CVaR_95_Hist_pct": round(cvar95_hist * 100.0, 2),
    }


def main():
    parser = argparse.ArgumentParser(description="Q1 Ablation Study (MV-Hist vs BL-Hist vs BL-IV) & Investor Risk Profiles.")
    parser.add_argument("--pkl-file", default=str(CACHE_DIR / "benchmark_30_runs_state.pkl"))
    parser.add_argument("--prices-cache", default=str(CACHE_DIR / "ftse100_hist_prices.csv"))
    parser.add_argument("--n-gen", type=int, default=1000)
    parser.add_argument("--pop-size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    state = load_state_pkl(args.pkl_file)
    df_assets = state["df_assets"]
    mu_bl_iv = state["mu_bl_iv"]
    Sigma_iv = state["Sigma_iv"]
    r_f = float(state["config"]["r_f"])

    lse_tickers = df_assets["lseTicker"].tolist()
    query_tickers = df_assets["queryTicker"].tolist()
    w_mkt = df_assets["w_mkt"].to_numpy(dtype=float)

    # Ambil harga harian untuk MV-Hist & BL-Hist serta historical VaR/CVaR
    df_prices = fetch_hist_prices(query_tickers, lse_tickers, Path(args.prices_cache))
    daily_rets = np.log(df_prices / df_prices.shift(1)).dropna()

    mu_hist = (daily_rets.mean() * 252.0).to_numpy(dtype=float)
    Sigma_hist = (daily_rets.cov() * 252.0).to_numpy(dtype=float)
    Sigma_hist = 0.5 * (Sigma_hist + Sigma_hist.T)

    # Investor views identik dengan bl_iv_portfolio_optimization.py
    n_assets = len(query_tickers)
    P = np.zeros((2, n_assets))
    P[0, 0] = 1.0
    P[1, 2] = 1.0
    P[1, -2] = -1.0
    Q = np.array([0.12, 0.04])

    _, mu_bl_hist, _ = black_litterman_iv(Sigma_hist, w_mkt, delta=2.5, tau=0.05, P=P, Q=Q)
    pi_iv_only, _, _ = black_litterman_iv(Sigma_iv, w_mkt, delta=2.5, tau=0.05, P=None, Q=None)

    models = [
        ("Black-Litterman (BL-Hist)", mu_bl_hist, Sigma_hist, "#ff7f0e", "-.", "^"),
        ("BS Equilibrium (No BL)", pi_iv_only, Sigma_iv, "#1f77b4", "--", "s"),
        ("Proposed BSL", mu_bl_iv, Sigma_iv, "#d62728", "-", "*"),
    ]

    ablation_rows = []
    ablation_fronts = {}
    bl_iv_W = None
    bl_iv_F = None

    for name, mu_m, Sig_m, col, ls, mk in models:
        ref_pt = np.array([float(-np.min(mu_m) + 0.05), float(np.max(np.diag(Sig_m)) + 0.05)])
        W_nd, F_nd, _, elapsed = run_mobpbo(
            mu_m, Sig_m, r_f, ref_pt, pop_size=args.pop_size, n_gen=args.n_gen, seed=args.seed
        )
        rets = -F_nd[:, 0]
        vols = np.sqrt(np.maximum(F_nd[:, 1], 1e-12))
        sharpes = (rets - r_f) / vols
        best_idx = int(np.argmax(sharpes))
        w_best = W_nd[best_idx]

        order = np.argsort(vols)
        ablation_fronts[name] = (vols[order] * 100.0, rets[order] * 100.0, col, ls, mk)

        m_dict = portfolio_risk_metrics(w_best, mu_m, Sig_m, daily_rets, r_f=r_f)
        ablation_rows.append({"Model": name, "Runtime_sec": round(elapsed, 2), **m_dict})

        if name == "Proposed BSL":
            bl_iv_W = W_nd
            bl_iv_F = F_nd

    df_ablation = pd.DataFrame(ablation_rows)
    CSV_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    ablation_csv = CSV_RESULTS_DIR / "q1_model_ablation_summary.csv"
    df_ablation.to_csv(ablation_csv, index=False)

    # Plot 1: Model Ablation Pareto Front (+ 50.000 Random Portfolios + Single Stocks)
    rand_vols, rand_rets, rand_sharpes = generate_random_portfolios(
        mu_bl_iv, Sigma_iv, r_f=r_f, n_portfolios=50_000, seed=args.seed
    )
    df_assets_plot = df_assets.copy()
    df_assets_plot["paretoRank"] = compute_pareto_ranks(
        df_assets_plot, risk_col="sigma_IV_pct", ret_col="mu_BL_IV_pct"
    )

    fig, ax = plt.subplots(figsize=(12.5, 7.8), dpi=300)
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
    cbar.set_label("Sharpe Ratio (Random Portfolios)", fontsize=16)
    cbar.ax.tick_params(labelsize=15)

    for name, (v_pct, r_pct, col, ls, mk) in ablation_fronts.items():
        is_prop = name == "Proposed BSL"
        step = max(1, len(v_pct) // 8)
        ax.plot(
            v_pct,
            r_pct,
            label=name,
            color=col,
            linestyle=ls,
            linewidth=2.6 if is_prop else 2.0,
            marker=mk,
            markersize=13 if is_prop else 8.5,
            markevery=step,
            markeredgecolor="black",
            markeredgewidth=1.0,
            zorder=5 if is_prop else 3,
        )

    single_rank_specs = [
        (1, "*", 360, "#ffd700"),
        (2, "s", 110, "#ff7f0e"),
        (3, "^", 85, "#2ca02c"),
    ]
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
            zorder=7,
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
            zorder=7,
        )
    for row_idx, row in df_assets_plot.iterrows():
        dy = 0.24 if (row_idx % 2 == 0) else -0.38
        ax.annotate(
            row["lseTicker"],
            (row["sigma_IV_pct"], row["mu_BL_IV_pct"]),
            xytext=(6, dy * 13),
            textcoords="offset points",
            fontsize=11.5,
            fontweight="normal",
            color="#111111",
            alpha=0.95,
            zorder=8,
        )

    ax.set_xlabel(r"Implied Volatility Risk $\sigma$ (%)", fontsize=18)
    ax.set_ylabel(r"Expected Return $\mu$ (%)", fontsize=18)
    ax.tick_params(axis="both", which="major", labelsize=16)
    ax.grid(True, linestyle=":", alpha=0.55)
    ax.legend(loc="upper left", frameon=True, fontsize=13)
    plt.tight_layout()
    ablation_png = FIGURES_DIR / "Model Ablation Pareto Front.png"
    plt.savefig(ablation_png, dpi=300)
    plt.close(fig)

    # 2. Investor Risk Profiles (Conservative, Balanced, Aggressive) dari Proposed BL-IV
    rets_iv = -bl_iv_F[:, 0]
    vols_iv = np.sqrt(np.maximum(bl_iv_F[:, 1], 1e-12))
    sharpes_iv = (rets_iv - r_f) / vols_iv

    idx_cons = int(np.argmin(vols_iv))
    idx_bal = int(np.argmax(sharpes_iv))
    idx_agg = int(np.argmax(rets_iv))

    profiles = [
        ("Conservative (Min-Risk)", bl_iv_W[idx_cons]),
        ("Balanced (Max-Sharpe)", bl_iv_W[idx_bal]),
        ("Aggressive (Max-Return)", bl_iv_W[idx_agg]),
    ]

    profile_rows = []
    profile_weights = {}
    for p_name, w_p in profiles:
        m = portfolio_risk_metrics(w_p, mu_bl_iv, Sigma_iv, daily_rets, r_f=r_f)
        top_idx = np.argsort(w_p)[::-1][:3]
        top_str = ", ".join(f"{lse_tickers[i]} ({w_p[i]*100:.1f}%)" for i in top_idx if w_p[i] >= 0.01)
        profile_rows.append({"Risk_Profile": p_name, **m, "Top_Holdings": top_str})
        profile_weights[p_name] = w_p * 100.0

    df_profiles = pd.DataFrame(profile_rows)
    profiles_csv = CSV_RESULTS_DIR / "q1_investor_risk_profiles.csv"
    df_profiles.to_csv(profiles_csv, index=False)

    # Plot 2: Investor Risk Profiles Allocation (Horizontal Stacked Bar)
    # Tampilkan aset yang bobotnya >= 2% pada minimal satu profil; sisanya gabung ke "Others"
    w_mat = np.vstack([profile_weights[p[0]] for p in profiles])
    major_mask = np.max(w_mat, axis=0) >= 2.0
    major_tickers = [t for t, m in zip(lse_tickers, major_mask) if m]
    major_w = w_mat[:, major_mask]
    others_w = np.sum(w_mat[:, ~major_mask], axis=1, keepdims=True)
    if np.any(others_w > 0.1):
        plot_labels = major_tickers + ["Others"]
        plot_w = np.hstack([major_w, others_w])
    else:
        plot_labels = major_tickers
        plot_w = major_w

    cmap = plt.get_cmap("tab20")
    fig, ax = plt.subplots(figsize=(11.5, 4.8), dpi=300)
    y_pos = np.arange(len(profiles))
    left = np.zeros(len(profiles))

    for j, lbl in enumerate(plot_labels):
        vals = plot_w[:, j]
        col = "#bbbbbb" if lbl == "Others" else cmap(j % 20)
        bars = ax.barh(y_pos, vals, left=left, height=0.52, label=lbl, color=col, edgecolor="black", linewidth=0.7)
        for idx_b, v in enumerate(vals):
            if v >= 6.0:
                ax.text(
                    left[idx_b] + v / 2.0,
                    y_pos[idx_b],
                    f"{v:.1f}%",
                    ha="center",
                    va="center",
                    fontsize=11.5,
                    fontweight="bold",
                    color="#111111",
                )
        left += vals

    ax.set_yticks(y_pos)
    ax.set_yticklabels([p[0] for p in profiles], fontsize=14)
    ax.set_xlabel("Portfolio Allocation (%)", fontsize=16)
    ax.set_xlim(0, 100)
    ax.tick_params(axis="x", labelsize=14)
    ax.invert_yaxis()
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=min(6, len(plot_labels)), frameon=True, fontsize=11.5)
    plt.tight_layout()
    profiles_png = FIGURES_DIR / "Investor Risk Profiles Allocation.png"
    plt.savefig(profiles_png, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print("=== MODEL ABLATION STUDY (MO-BPBO, 1000 GEN) ===\n")
    print(df_ablation.to_string(index=False))
    print("\n=== INVESTOR RISK PROFILES (PROPOSED BL-IV) ===\n")
    print(df_profiles.to_string(index=False))
    print("\nOutput tersimpan ke:")
    print(f"- {ablation_csv}")
    print(f"- {profiles_csv}")
    print(f"- {ablation_png}")
    print(f"- {profiles_png}")


if __name__ == "__main__":
    main()
