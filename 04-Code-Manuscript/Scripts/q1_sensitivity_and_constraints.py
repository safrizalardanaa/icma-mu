import argparse
from pathlib import Path
import sys
import time
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from benchmark_30_runs import load_state_pkl
from bl_iv_portfolio_optimization import black_litterman_iv
from compare_metaheuristics import (
    compute_hypervolume_2d,
    fast_non_dominated_sort,
    non_dominated_mask,
    run_mobpbo,
)
from plot_single_stock_pareto import compute_pareto_ranks, generate_random_portfolios

PROJECT_ROOT = SCRIPT_DIR.parent
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


def repair_cardinality_box(w: np.ndarray, K: int, lb: float = 0.05, ub: float = 1.0) -> np.ndarray:
    """Proyeksi eksak ke kendala Cardinality (tepat K aset aktif) + Floor/Box Constraint (lb <= w_i <= ub, sum=1)."""
    w = np.maximum(np.asarray(w, dtype=float), 0.0)
    n = len(w)
    top_idx = np.argsort(w)[::-1][:K]
    w_k = np.zeros(n, dtype=float)
    vals = w[top_idx].copy()

    rem = max(0.0, 1.0 - K * lb)
    s = float(np.sum(vals))
    if ub >= lb + rem - 1e-12:
        # Closed-form eksak O(K) saat hanya ada batas bawah (floor constraint w_i >= lb)
        if rem <= 1e-12:
            vals = np.full(K, 1.0 / K)
        elif s <= 1e-12:
            vals = np.full(K, 1.0 / K)
        else:
            vals = lb + rem * (vals / s)
        w_k[top_idx] = vals
        return w_k

    if s <= 1e-12:
        vals = np.full(K, 1.0 / K)
    else:
        vals = vals / s

    # Iteratif clip & redistribusi saat ada batas atas ub aktif
    for _ in range(30):
        vals = np.clip(vals, lb, ub)
        diff = 1.0 - float(np.sum(vals))
        if abs(diff) < 1e-10:
            break
        if diff > 0:
            free = vals < ub - 1e-12
            if not np.any(free):
                break
            vals[free] += diff / float(np.sum(free))
        else:
            free = vals > lb + 1e-12
            if not np.any(free):
                break
            vals[free] += diff / float(np.sum(free))
    vals = np.clip(vals, lb, ub)
    vals = vals / np.sum(vals)
    w_k[top_idx] = vals
    return w_k


def run_constrained_mobpbo(
    mu: np.ndarray,
    Sigma: np.ndarray,
    r_f: float,
    ref_point: np.ndarray,
    K: int,
    lb: float = 0.05,
    ub: float = 0.25,
    pop_size: int = 100,
    n_gen: int = 1000,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Menjalankan MO-BPBO dengan kendala realistis Cardinality (K aset) + Box Constraint [lb, ub]."""
    from compare_metaheuristics import Multi_Objective_BPBO

    n_assets = len(mu)

    def obj_func(x: np.ndarray) -> np.ndarray:
        w = repair_cardinality_box(x, K=K, lb=lb, ub=ub)
        ret = float(w @ mu)
        var = float(w @ Sigma @ w)
        return np.array([-ret, var], dtype=float)

    t0 = time.perf_counter()
    ParetoPos, ParetoFit, _, _ = Multi_Objective_BPBO(
        objective_function=obj_func,
        lower_bound=np.zeros(n_assets),
        upper_bound=np.ones(n_assets),
        max_iter=n_gen,
        Pi=0.7,
        pop_size=pop_size,
        seed=seed,
        stopping_criterion="max_iter",
        expected_simple_returns=mu,
        Sigma_MBS=Sigma,
        RISK_FREE_RATE=r_f,
    )
    elapsed = time.perf_counter() - t0

    W_rep = np.array([repair_cardinality_box(x, K=K, lb=lb, ub=ub) for x in ParetoPos], dtype=float)
    F_rep = np.array([[-float(w @ mu), float(w @ Sigma @ w)] for w in W_rep], dtype=float)
    nd = non_dominated_mask(F_rep)
    return W_rep[nd], F_rep[nd], elapsed


def main():
    parser = argparse.ArgumentParser(description="Q1 Sensitivity Analysis (delta, tau) & Cardinality+Box Constraints.")
    parser.add_argument("--pkl-file", default=str(CACHE_DIR / "benchmark_30_runs_state.pkl"))
    parser.add_argument("--n-gen", type=int, default=1000)
    parser.add_argument("--pop-size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--delta-only", action="store_true", help="Hanya jalankan ulang sensitivity delta & perbarui plot/CSV.")
    parser.add_argument("--sensitivity-only", action="store_true", help="Hanya jalankan ulang sensitivity delta & tau tanpa cardinality.")
    parser.add_argument("--cardinality-only", action="store_true", help="Hanya jalankan ulang cardinality constraints & perbarui plot/CSV.")
    args = parser.parse_args()

    state = load_state_pkl(args.pkl_file)
    df_assets = state["df_assets"]
    mu_bl_iv = state["mu_bl_iv"]
    Sigma_iv = state["Sigma_iv"]
    ref_point = state["ref_point"]
    r_f = float(state["config"]["r_f"])
    w_mkt = df_assets["w_mkt"].to_numpy(dtype=float)

    n_assets = len(w_mkt)
    P = np.zeros((2, n_assets))
    P[0, 0] = 1.0
    P[1, 2] = 1.0
    P[1, -2] = -1.0
    Q = np.array([0.12, 0.04])

    sens_dir = FIGURES_DIR / "Sensitivity Analysis"
    sens_dir.mkdir(parents=True, exist_ok=True)
    CSV_RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------
    # 1. SENSITIVITY ANALYSIS: delta in {1.5, 2.5, 3.5} & tau in {0.01, 0.05, 0.10, 0.25}
    # -------------------------------------------------------------
    sens_rows = []

    # -------------------------------------------------------------
    # 2. CARDINALITY + FLOOR CONSTRAINTS (NP-hard MIQP: K in {3, 5, 8, 10, 15, 20}, w_i >= 5%)
    # -------------------------------------------------------------
    def run_cardinality_section():
        card_rows = []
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

        # Baseline Unconstrained MO-BPBO
        W_u, F_u, _, t_u = run_mobpbo(
            mu_bl_iv, Sigma_iv, r_f, ref_point, pop_size=args.pop_size, n_gen=args.n_gen, seed=args.seed
        )
        rets_u = -F_u[:, 0]
        vols_u = np.sqrt(np.maximum(F_u[:, 1], 1e-12))
        sharpes_u = (rets_u - r_f) / vols_u
        ord_u = np.argsort(vols_u)
        ax.plot(
            vols_u[ord_u] * 100.0,
            rets_u[ord_u] * 100.0,
            label="Unconstrained (BSL)",
            color="#111111",
            linestyle="-",
            linewidth=2.6,
            zorder=6,
        )
        bi_u = int(np.argmax(sharpes_u))
        hhi_u = float(np.sum(W_u[bi_u] ** 2))
        card_rows.append(
            {
                "Constraint_Setting": "Unconstrained",
                "K_Assets": int(np.sum(W_u[bi_u] >= 0.01)),
                "Floor_Bound": "w_i >= 0%",
                "Best_Sharpe": round(float(sharpes_u[bi_u]), 6),
                "Hypervolume": round(compute_hypervolume_2d(F_u, ref_point), 6),
                "Max_Single_Weight_pct": round(float(np.max(W_u[bi_u]) * 100.0), 2),
                "HHI": round(hhi_u, 6),
                "Effective_N": round(1.0 / hhi_u, 2),
                "Runtime_sec": round(t_u, 2),
            }
        )

        card_specs = [
            (3, 0.05, 1.0, "#d62728", "--", "*"),
            (5, 0.05, 1.0, "#ff7f0e", "-.", "P"),
            (8, 0.05, 1.0, "#1f77b4", "--", "s"),
            (10, 0.05, 1.0, "#2ca02c", "-.", "^"),
            (15, 0.05, 1.0, "#9467bd", "--", "D"),
            (20, 0.05, 1.0, "#8c564b", ":", "v"),
        ]
        for idx_c, (K, lb, ub, col, ls, mk) in enumerate(card_specs):
            W_c, F_c, t_c = run_constrained_mobpbo(
                mu_bl_iv, Sigma_iv, r_f, ref_point, K=K, lb=lb, ub=ub, pop_size=args.pop_size, n_gen=args.n_gen, seed=args.seed
            )
            rets_c = -F_c[:, 0]
            vols_c = np.sqrt(np.maximum(F_c[:, 1], 1e-12))
            sharpes_c = (rets_c - r_f) / vols_c
            ord_c = np.argsort(vols_c)
            step = max(1, len(ord_c) // 7)
            offset = idx_c % step
            mark_idx = list(range(offset, len(ord_c), step))
            ax.plot(
                vols_c[ord_c] * 100.0,
                rets_c[ord_c] * 100.0,
                label=rf"$K={K},\ w_i \geq 5\%$",
                color=col,
                linestyle=ls,
                linewidth=2.0,
                alpha=0.9,
                marker=mk,
                markersize=11.5 if mk == "*" else 8.5,
                markevery=mark_idx,
                markeredgecolor="black",
                markeredgewidth=1.0,
                zorder=5 if K == 3 else 4,
            )
            bi_c = int(np.argmax(sharpes_c))
            hhi_c = float(np.sum(W_c[bi_c] ** 2))
            card_rows.append(
                {
                    "Constraint_Setting": f"Cardinality K={K} + Floor",
                    "K_Assets": K,
                    "Floor_Bound": f"w_i >= {int(lb*100)}%",
                    "Best_Sharpe": round(float(sharpes_c[bi_c]), 6),
                    "Hypervolume": round(compute_hypervolume_2d(F_c, ref_point), 6),
                    "Max_Single_Weight_pct": round(float(np.max(W_c[bi_c]) * 100.0), 2),
                    "HHI": round(hhi_c, 6),
                    "Effective_N": round(1.0 / hhi_c, 2),
                    "Runtime_sec": round(t_c, 2),
                }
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
                zorder=8,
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
                zorder=8,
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
                zorder=9,
            )

        ax.set_xlabel(r"Implied Volatility Risk $\sigma$ (%)", fontsize=18)
        ax.set_ylabel(r"BSL Posterior Expected Return $\mu_{BSL}$ (%)", fontsize=18)
        ax.tick_params(axis="both", which="major", labelsize=16)
        ax.grid(True, linestyle=":", alpha=0.55)
        ax.legend(loc="upper left", frameon=True, fontsize=12.0, ncol=2, columnspacing=1.0, handletextpad=0.5)
        plt.tight_layout()
        card_png = FIGURES_DIR / "Constrained Cardinality Pareto Front.png"
        plt.savefig(card_png, dpi=300)
        plt.close(fig)

        df_card = pd.DataFrame(card_rows)
        card_csv = CSV_RESULTS_DIR / "q1_cardinality_constraints.csv"
        df_card.to_csv(card_csv, index=False)
        print("\n=== CARDINALITY & FLOOR CONSTRAINTS (NP-HARD MIQP, MO-BPBO 1000 GEN) ===\n")
        print(df_card.to_string(index=False))
        print(f"\nOutput tersimpan ke:\n- {card_csv}\n- {card_png}")
        return df_card, card_csv, card_png

    if args.cardinality_only:
        run_cardinality_section()
        return

    # 1A. Delta sensitivity (grid seragam 0.0 s.d. 4.0)
    delta_list = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
    delta_palette = {
        0.0: ("#7f7f7f", ":", "v"),
        0.5: ("#8c564b", "--", "<"),
        1.0: ("#e377c2", "-.", ">"),
        1.5: ("#17becf", "--", "D"),
        2.0: ("#9467bd", "-.", "P"),
        2.5: ("#ff7f0e", "--", "h"),
        3.0: ("#1f77b4", "-.", "s"),
        3.5: ("#2ca02c", "--", "^"),
        4.0: ("#d62728", "-", "*"),
    }

    delta_results = []
    for d_val in delta_list:
        _, mu_d, _ = black_litterman_iv(Sigma_iv, w_mkt, delta=d_val, tau=0.05, P=P, Q=Q)
        ref_d = np.array([float(-np.min(mu_d) + 0.02), float(np.max(np.diag(Sigma_iv)) + 0.02)])
        W_nd, F_nd, _, elapsed = run_mobpbo(
            mu_d, Sigma_iv, r_f, ref_d, pop_size=args.pop_size, n_gen=args.n_gen, seed=args.seed
        )
        rets = -F_nd[:, 0]
        vols = np.sqrt(np.maximum(F_nd[:, 1], 1e-12))
        sharpes = (rets - r_f) / vols
        order = np.argsort(vols)
        best_i = int(np.argmax(sharpes))
        delta_results.append((d_val, vols[order], rets[order], float(sharpes[best_i])))
        sens_rows.append(
            {
                "Parameter": "delta",
                "Value": d_val,
                "Best_Sharpe": round(float(sharpes[best_i]), 6),
                "Best_Return_pct": round(float(rets[best_i] * 100.0), 2),
                "Best_Vol_pct": round(float(vols[best_i] * 100.0), 2),
                "Min_Vol_pct": round(float(vols.min() * 100.0), 2),
                "Max_Return_pct": round(float(rets.max() * 100.0), 2),
                "Active_Assets_gt1pct": int(np.sum(W_nd[best_i] >= 0.01)),
                "Runtime_sec": round(elapsed, 2),
            }
        )

    best_delta = max(delta_results, key=lambda x: x[3])[0]

    fig, ax = plt.subplots(figsize=(10.5, 6.6), dpi=300)
    for idx_d, (d_val, vols_ord, rets_ord, _) in enumerate(delta_results):
        col, ls, mk = delta_palette[d_val]
        is_best = d_val == best_delta
        step = max(1, len(vols_ord) // 7)
        offset = idx_d % step
        mark_idx = list(range(offset, len(vols_ord), step))
        ax.plot(
            vols_ord * 100.0,
            rets_ord * 100.0,
            label=(rf"$\delta = {d_val:g}$ (Baseline)" if is_best else rf"$\delta = {d_val:g}$"),
            color="#d62728" if is_best else col,
            linestyle="-" if is_best else ls,
            linewidth=2.6 if is_best else 1.4,
            alpha=1.0 if is_best else 0.85,
            marker="*" if is_best else mk,
            markersize=14.0 if is_best else 8.0,
            markevery=mark_idx,
            markeredgecolor="black",
            markeredgewidth=1.0,
            zorder=6 if is_best else 3,
        )
    ax.set_xlabel(r"Implied Volatility Risk $\sigma$ (%)", fontsize=22)
    ax.set_ylabel(r"Expected Return $\mu_{BSL}$ (%)", fontsize=22)
    ax.tick_params(axis="both", which="major", labelsize=20)
    ax.grid(True, linestyle=":", alpha=0.55)
    ax.legend(loc="upper left", frameon=True, fontsize=15.0, ncol=3, columnspacing=0.65, handletextpad=0.35, handlelength=1.4)
    plt.tight_layout()
    delta_png = sens_dir / "Sensitivity Delta Pareto Front.png"
    plt.savefig(delta_png, dpi=300)
    plt.close(fig)

    if args.delta_only:
        sens_csv = CSV_RESULTS_DIR / "q1_sensitivity_analysis.csv"
        df_delta = pd.DataFrame(sens_rows)
        if sens_csv.exists():
            df_old = pd.read_csv(sens_csv)
            df_tau_old = df_old[df_old["Parameter"] != "delta"]
            df_sens = pd.concat([df_delta, df_tau_old], ignore_index=True)
        else:
            df_sens = df_delta
        df_sens.to_csv(sens_csv, index=False)
        print(f"Best delta (Baseline): delta = {best_delta:g}\n")
        print("=== SENSITIVITY ANALYSIS DELTA (MO-BPBO, 1000 GEN) ===\n")
        print(df_delta.to_string(index=False))
        print(f"\nOutput tersimpan ke:\n- {delta_png}\n- {sens_csv}")
        return

    # 1B. Tau sensitivity
    tau_list = [0.01, 0.05, 0.10, 0.25]
    tau_styles = {
        0.01: ("#1f77b4", "--", "s"),
        0.05: ("#d62728", "-", "*"),
        0.10: ("#2ca02c", "-.", "^"),
        0.25: ("#9467bd", ":", "D"),
    }
    fig, ax = plt.subplots(figsize=(9.5, 6.2), dpi=300)
    for t_val in tau_list:
        _, mu_t, _ = black_litterman_iv(Sigma_iv, w_mkt, delta=2.5, tau=t_val, P=P, Q=Q)
        ref_t = np.array([float(-np.min(mu_t) + 0.02), float(np.max(np.diag(Sigma_iv)) + 0.02)])
        W_nd, F_nd, _, elapsed = run_mobpbo(
            mu_t, Sigma_iv, r_f, ref_t, pop_size=args.pop_size, n_gen=args.n_gen, seed=args.seed
        )
        rets = -F_nd[:, 0]
        vols = np.sqrt(np.maximum(F_nd[:, 1], 1e-12))
        sharpes = (rets - r_f) / vols
        order = np.argsort(vols)
        col, ls, mk = tau_styles[t_val]
        is_base = t_val == 0.05
        ax.plot(
            vols[order] * 100.0,
            rets[order] * 100.0,
            label=rf"$\tau = {t_val}$" + (" (Baseline)" if is_base else ""),
            color=col,
            linestyle=ls,
            linewidth=2.5 if is_base else 1.8,
            marker=mk,
            markersize=13 if is_base else 8.5,
            markevery=max(1, len(order) // 8),
            markeredgecolor="black",
            markeredgewidth=1.0,
            zorder=5 if is_base else 3,
        )
        best_i = int(np.argmax(sharpes))
        sens_rows.append(
            {
                "Parameter": "tau",
                "Value": t_val,
                "Best_Sharpe": round(float(sharpes[best_i]), 6),
                "Best_Return_pct": round(float(rets[best_i] * 100.0), 2),
                "Best_Vol_pct": round(float(vols[best_i] * 100.0), 2),
                "Min_Vol_pct": round(float(vols.min() * 100.0), 2),
                "Max_Return_pct": round(float(rets.max() * 100.0), 2),
                "Active_Assets_gt1pct": int(np.sum(W_nd[best_i] >= 0.01)),
                "Runtime_sec": round(elapsed, 2),
            }
        )
    ax.set_xlabel(r"Implied Volatility Risk $\sigma$ (%)", fontsize=22)
    ax.set_ylabel(r"Expected Return $\mu_{BSL}$ (%)", fontsize=22)
    ax.tick_params(axis="both", which="major", labelsize=20)
    ax.grid(True, linestyle=":", alpha=0.55)
    ax.legend(loc="upper left", frameon=True, fontsize=17.0)
    plt.tight_layout()
    tau_png = sens_dir / "Sensitivity Tau Pareto Front.png"
    plt.savefig(tau_png, dpi=300)
    plt.close(fig)

    df_sens = pd.DataFrame(sens_rows)
    sens_csv = CSV_RESULTS_DIR / "q1_sensitivity_analysis.csv"
    df_sens.to_csv(sens_csv, index=False)

    print("=== SENSITIVITY ANALYSIS (MO-BPBO, 1000 GEN) ===\n")
    print(df_sens.to_string(index=False))
    print(f"\nOutput sensitivity tersimpan ke:\n- {sens_csv}\n- {delta_png}\n- {tau_png}")
    if not args.sensitivity_only:
        run_cardinality_section()


if __name__ == "__main__":
    main()
