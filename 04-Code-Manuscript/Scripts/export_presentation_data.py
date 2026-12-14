from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, rankdata, studentized_range

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from benchmark_30_runs import RUNNERS, load_state_pkl
from bl_iv_portfolio_optimization import black_litterman_iv
from compare_metaheuristics import run_mobpbo
from plot_single_stock_pareto import compute_pareto_ranks, generate_random_portfolios
from q1_ablation_and_profiles import fetch_hist_prices, portfolio_risk_metrics
from q1_sensitivity_and_constraints import run_constrained_mobpbo

PROJECT_ROOT = SCRIPT_DIR.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
CACHE_DIR = PROJECT_ROOT / "Cache"
OUT_JS = WORKSPACE_ROOT / "01-Presentasi-ICMA-MU" / "assets" / "data" / "results-data.js"


def _boxplot_stats(arr: np.ndarray) -> dict:
    arr = np.asarray(arr, dtype=float)
    q1, med, q3 = np.percentile(arr, [25, 50, 75])
    iqr = q3 - q1
    lo_fence = q1 - 1.5 * iqr
    hi_fence = q3 + 1.5 * iqr
    inside = arr[(arr >= lo_fence) & (arr <= hi_fence)]
    w_lo = float(np.min(inside)) if len(inside) else float(q1)
    w_hi = float(np.max(inside)) if len(inside) else float(q3)
    fliers = [round(float(v), 3) for v in arr[(arr < lo_fence) | (arr > hi_fence)]]
    return {
        "wLo": round(w_lo, 3),
        "q1": round(float(q1), 3),
        "med": round(float(med), 3),
        "q3": round(float(q3), 3),
        "wHi": round(w_hi, 3),
        "mean": round(float(np.mean(arr)), 3),
        "iqr": round(float(iqr), 3),
        "fliers": fliers,
    }


def _worker_curve(task: tuple) -> tuple:
    kind, key, mu, Sigma, r_f, ref_pt, extra = task
    if kind == "card":
        K, lb, ub = extra
        W_nd, F_nd, _ = run_constrained_mobpbo(
            mu, Sigma, r_f, ref_pt, K=K, lb=lb, ub=ub, pop_size=100, n_gen=1000, seed=42
        )
    else:
        W_nd, F_nd, _, _ = run_mobpbo(
            mu, Sigma, r_f, ref_pt, pop_size=100, n_gen=1000, seed=42
        )
    rets = -F_nd[:, 0]
    vols = np.sqrt(np.maximum(F_nd[:, 1], 1e-12))
    sharpes = (rets - r_f) / vols
    order = np.argsort(vols)
    best_i = int(np.argmax(sharpes))
    pts = [
        [round(float(vols[idx] * 100.0), 3), round(float(rets[idx] * 100.0), 3), round(float(sharpes[idx]), 4)]
        for idx in order
    ]
    w_best = [round(float(v * 100.0), 3) for v in W_nd[best_i]]
    extra_out = {}
    if kind == "ablation" and key == "Proposed BSL":
        idx_cons = int(np.argmin(vols))
        idx_bal = best_i
        idx_agg = int(np.argmax(rets))
        extra_out["profilesW"] = {
            "Conservative (Min-Risk)": [round(float(v * 100.0), 3) for v in W_nd[idx_cons]],
            "Balanced (Max-Sharpe)": [round(float(v * 100.0), 3) for v in W_nd[idx_bal]],
            "Aggressive (Max-Return)": [round(float(v * 100.0), 3) for v in W_nd[idx_agg]],
        }
        extra_out["profilesPts"] = {
            "Conservative (Min-Risk)": [round(float(vols[idx_cons] * 100.0), 3), round(float(rets[idx_cons] * 100.0), 3), round(float(sharpes[idx_cons]), 4)],
            "Balanced (Max-Sharpe)": [round(float(vols[idx_bal] * 100.0), 3), round(float(rets[idx_bal] * 100.0), 3), round(float(sharpes[idx_bal]), 4)],
            "Aggressive (Max-Return)": [round(float(vols[idx_agg] * 100.0), 3), round(float(rets[idx_agg] * 100.0), 3), round(float(sharpes[idx_agg]), 4)],
        }
    return kind, key, pts, w_best, [round(float(vols[best_i] * 100.0), 3), round(float(rets[best_i] * 100.0), 3), round(float(sharpes[best_i]), 4)], extra_out


def main() -> None:
    state = load_state_pkl(str(CACHE_DIR / "benchmark_30_runs_state.pkl"))
    df_assets = state["df_assets"].copy()
    mu_bl_iv = state["mu_bl_iv"]
    Sigma_iv = state["Sigma_iv"]
    ref_point = state["ref_point"]
    r_f = float(state["config"]["r_f"])

    df_assets["paretoRank"] = compute_pareto_ranks(df_assets, risk_col="sigma_IV_pct", ret_col="mu_BL_IV_pct")
    tickers = df_assets["lseTicker"].tolist()
    query_tickers = df_assets["queryTicker"].tolist()
    w_mkt = df_assets["w_mkt"].to_numpy(dtype=float)

    # 1. Single-stock assets
    assets_list = []
    for _, row in df_assets.iterrows():
        assets_list.append(
            {
                "ticker": row["lseTicker"],
                "adr": row["queryTicker"],
                "company": row["company"],
                "vol": round(float(row["sigma_IV_pct"]), 3),
                "ret": round(float(row["mu_BL_IV_pct"]), 3),
                "pi": round(float(row["pi_IV_pct"]), 3),
                "wMkt": round(float(row["w_mkt_pct"]), 2),
                "wMinVar": round(float(row["w_minVar_pct"]), 2),
                "wMaxSR": round(float(row["w_maxSharpe_pct"]), 2),
                "rank": int(row["paretoRank"]),
            }
        )

    # 2. Exact SLSQP front
    df_slsqp = pd.read_csv(CSV_DATA_DIR / "ftse100_slsqp_pareto_front.csv").sort_values("portfolioVolatility")
    slsqp_pts = [
        [round(float(r["portfolioVolatility"] * 100.0), 3), round(float(r["expectedReturn"] * 100.0), 3), round(float(r["sharpeRatio"]), 4)]
        for _, r in df_slsqp.iterrows()
    ]

    # 3. 50,000 Dirichlet random portfolios -> fine grid representative sampling (~3,200 pts)
    rv, rr, rs = generate_random_portfolios(mu_bl_iv, Sigma_iv, r_f=r_f, n_portfolios=50_000, seed=42)
    vmin, vmax = float(rv.min()), float(rv.max())
    rmin, rmax = float(rr.min()), float(rr.max())
    gx = np.clip(((rv - vmin) / max(vmax - vmin, 1e-9) * 150).astype(int), 0, 150)
    gy = np.clip(((rr - rmin) / max(rmax - rmin, 1e-9) * 110).astype(int), 0, 110)
    bins: dict[tuple[int, int], int] = {}
    for idx in range(len(rv)):
        key = (int(gx[idx]), int(gy[idx]))
        prev = bins.get(key)
        if prev is None or rs[idx] > rs[prev]:
            bins[key] = idx
    cloud_pts = [
        [round(float(rv[i]), 2), round(float(rr[i]), 2), round(float(rs[i]), 3)]
        for i in bins.values()
    ]

    # 4. Single-run 9 metaheuristic Pareto fronts + styles from compare_metaheuristics.py & benchmark_30_runs.py
    compare_styles = {
        "NSGA-II": {"color": "#1f77b4", "ls": "solid", "marker": "o"},
        "MOEA/D":  {"color": "#d62728", "ls": "dash",  "marker": "^"},
        "MO-BPBO": {"color": "#2ca02c", "ls": "dashdot", "marker": "D"},
        "MO-CCO":  {"color": "#9467bd", "ls": "dot",   "marker": "s"},
        "MO-BCO":  {"color": "#ff7f0e", "ls": "dashdot", "marker": "P"},
        "MO-DRA":  {"color": "#8c564b", "ls": "dash",  "marker": "v"},
        "MO-CGO":  {"color": "#17becf", "ls": "dashdot", "marker": "*"},
        "MO-ECO":  {"color": "#bcbd22", "ls": "dashdot", "marker": "h"},
        "MOPSO":   {"color": "#008080", "ls": "dot",   "marker": "<"},
    }
    bench30_styles = {
        k: {"color": v[1]["color"], "marker": v[1]["marker"]}
        for k, v in RUNNERS.items()
    }

    df_fronts = pd.read_csv(CSV_RESULTS_DIR / "single_run_pareto_fronts.csv")
    pareto_9 = {}
    for algo in sorted(compare_styles.keys()):
        sub = df_fronts[df_fronts["algorithm"] == algo].sort_values("portfolioVolatility")
        pareto_9[algo] = [
            [round(float(r["portfolioVolatility"] * 100.0), 3), round(float(r["expectedReturn"] * 100.0), 3), round(float(r["sharpeRatio"]), 4)]
            for _, r in sub.iterrows()
        ]

    # 5. 30-Run Convergence (mean & std across 30 seeds)
    df_hist = state["df_hist"]
    all_gens = sorted(df_hist["generation"].unique())
    keep_gens = [int(g) for g in all_gens if g <= 30 or g % 10 == 0 or g == all_gens[-1]]
    conv30 = {"gens": keep_gens, "bestSharpe": {}, "hypervolume": {}}
    df_h_sub = df_hist[df_hist["generation"].isin(keep_gens)]
    for col, digits in [("bestSharpe", 5), ("hypervolume", 6)]:
        grp = df_h_sub.groupby(["algorithm", "generation"])[col].agg(["mean", "std"]).reset_index()
        for algo in sorted(bench30_styles.keys()):
            s_a = grp[grp["algorithm"] == algo].sort_values("generation")
            conv30[col][algo] = {
                "mean": [round(float(v), digits) for v in s_a["mean"]],
                "std":  [round(float(0.0 if np.isnan(v) else v), digits) for v in s_a["std"]],
            }

    # 6. 30-Run Raw Distributions, Table 2, Pairwise Holm-Wilcoxon + A12, Friedman Heatmap & CD
    df_runs = pd.read_csv(CSV_RESULTS_DIR / "benchmark_30_runs_raw.csv")
    df_fried = pd.read_csv(CSV_RESULTS_DIR / "q1_friedman_nemenyi_ranks.csv")
    df_pairs = pd.read_csv(CSV_RESULTS_DIR / "q1_wilcoxon_holm_a12.csv")

    algos_sorted_alpha = sorted(bench30_styles.keys())
    runs30_box = {}
    for m_col in ["final_SR", "final_HV", "IGD", "Spacing", "runtime_sec"]:
        runs30_box[m_col] = {}
        for algo in algos_sorted_alpha:
            vals = df_runs[df_runs["algorithm"] == algo][m_col].to_numpy(dtype=float)
            st_b = _boxplot_stats(vals)
            # Keep higher precision for HV/IGD/Spacing
            q1, med, q3 = np.percentile(vals, [25, 50, 75])
            st_b.update({
                "q1": round(float(q1), 6),
                "med": round(float(med), 6),
                "q3": round(float(q3), 6),
                "wLo": round(float(np.min(vals)), 6),
                "wHi": round(float(np.max(vals)), 6),
                "mean": round(float(np.mean(vals)), 6),
                "std": round(float(np.std(vals, ddof=1)), 6),
            })
            runs30_box[m_col][algo] = st_b

    # Pairwise vs MO-BPBO lookup
    vs_mobpbo = {}
    metrics_meta = [
        ("final_SR", True, "Best SR"),
        ("final_HV", True, "HV"),
        ("IGD", False, "IGD"),
        ("Spacing", False, "Spacing"),
        ("runtime_sec", False, "Runtime"),
    ]
    for m_col, higher_better, _ in metrics_meta:
        vs_mobpbo[m_col] = {}
        sub_p = df_pairs[df_pairs["Metric"] == m_col]
        for _, r in sub_p.iterrows():
            a, b = r["Algo_A"], r["Algo_B"]
            if a == "MO-BPBO" or b == "MO-BPBO":
                other = b if a == "MO-BPBO" else a
                # Ensure A12 reflects P(MO-BPBO better than other)
                a12_raw = float(r["A12_A_over_B"])
                a12_prop = a12_raw if a == "MO-BPBO" else round(1.0 - a12_raw, 4)
                vs_mobpbo[m_col][other] = {
                    "pHolm": float(r["p_holm"]),
                    "pRaw": float(r["p_raw"]),
                    "sig": bool(r["Sig_Holm_0.05"]),
                    "a12": round(a12_prop, 4),
                    "effect": str(r["Effect_Size"]),
                }

    # Friedman Heatmap exact computation (matching q1_statistical_analysis.py lines 155-182)
    std_ranks_by_metric = {}
    for m_col, _, _ in metrics_meta:
        pivot = df_runs.pivot(index="run", columns="algorithm", values=m_col)[algos_sorted_alpha]
        std_vals = np.std(pivot.to_numpy(dtype=float), axis=0, ddof=1)
        sr = rankdata(std_vals, method="average")
        std_ranks_by_metric[m_col] = {algos_sorted_alpha[j]: float(sr[j]) for j in range(len(algos_sorted_alpha))}

    rank_dict = {}
    for algo in algos_sorted_alpha:
        vals = []
        for m_col, _, _ in metrics_meta:
            mean_r = float(df_fried[(df_fried["Metric"] == m_col) & (df_fried["Algorithm"] == algo)]["Friedman_AvgRank"].iloc[0])
            std_r = float(std_ranks_by_metric[m_col][algo])
            vals.extend([round(mean_r, 2), round(std_r, 2)])
        overall = float(np.mean(vals))
        vals.append(round(overall, 2))
        rank_dict[algo] = vals

    fried_algos_sorted = sorted(algos_sorted_alpha, key=lambda a: rank_dict[a][-1])
    fried_cols = ["SR Mean", "SR Std", "HV Mean", "HV Std", "IGD Mean", "IGD Std", "SP Mean", "SP Std", "Time Mean", "Time Std", "Overall Avg"]
    fried_matrix = [rank_dict[a] for a in fried_algos_sorted]

    cd_val = float(df_fried["Nemenyi_CD_0.05"].iloc[0])
    cd_by_metric = {}
    for m_col, hb, m_lbl in metrics_meta:
        sub_f = df_fried[df_fried["Metric"] == m_col].sort_values("Friedman_AvgRank")
        cd_by_metric[m_col] = {
            "label": m_lbl,
            "higherBetter": hb,
            "chi2": round(float(sub_f["Friedman_Chi2"].iloc[0]), 2),
            "p": float(sub_f["Friedman_p"].iloc[0]),
            "cd": round(cd_val, 4),
            "items": [
                {"algo": r["Algorithm"], "rank": round(float(r["Friedman_AvgRank"]), 4), "mean": float(r["Mean"]), "std": float(r["Std"])}
                for _, r in sub_f.iterrows()
            ],
        }

    # 7. Weights Heatmap (10x22) & 30-Run Boxplots (9x22)
    df_w = pd.read_csv(CSV_RESULTS_DIR / "benchmark_30_weights_sharpe.csv")
    w_heat_rows = []
    w_heat_labels = []
    w_boxplots = {}
    global_max_w = float(df_w[tickers].to_numpy(dtype=float).max() * 100.0)
    y_upper_w = float(max(60.0, np.ceil(global_max_w / 5.0) * 5.0))

    for algo in algos_sorted_alpha:
        sub_w = df_w[df_w["algorithm"] == algo]
        w_heat_rows.append([round(float(v), 2) for v in (sub_w[tickers].mean(axis=0) * 100.0).to_numpy()])
        w_heat_labels.append(algo)
        w_boxplots[algo] = [_boxplot_stats(sub_w[t].to_numpy(dtype=float) * 100.0) for t in tickers]

    slsqp_map = dict(zip(df_assets["lseTicker"], df_assets["w_maxSharpe_pct"]))
    w_heat_rows.append([round(float(slsqp_map.get(t, 0.0)), 2) for t in tickers])
    w_heat_labels.append("SLSQP")

    # 8. Parallel computation of exact Pareto curves for Ablation, Delta, Tau, Cardinality, and Profiles
    df_prices = fetch_hist_prices(query_tickers, tickers, CACHE_DIR / "ftse100_hist_prices.csv")
    daily_rets = np.log(df_prices / df_prices.shift(1)).dropna()
    Sigma_hist = (daily_rets.cov() * 252.0).to_numpy(dtype=float)
    Sigma_hist = 0.5 * (Sigma_hist + Sigma_hist.T)

    n_assets = len(tickers)
    P = np.zeros((2, n_assets))
    P[0, 0] = 1.0
    P[1, 2] = 1.0
    P[1, -2] = -1.0
    Q = np.array([0.12, 0.04])

    _, mu_bl_hist, _ = black_litterman_iv(Sigma_hist, w_mkt, delta=2.5, tau=0.05, P=P, Q=Q)
    pi_iv_only, _, _ = black_litterman_iv(Sigma_iv, w_mkt, delta=2.5, tau=0.05, P=None, Q=None)

    tasks = []
    for name, mu_m, Sig_m in [
        ("Black-Litterman (BL-Hist)", mu_bl_hist, Sigma_hist),
        ("BS Equilibrium (No BL)", pi_iv_only, Sigma_iv),
        ("Proposed BSL", mu_bl_iv, Sigma_iv),
    ]:
        ref_pt = np.array([float(-np.min(mu_m) + 0.05), float(np.max(np.diag(Sig_m)) + 0.05)])
        tasks.append(("ablation", name, mu_m, Sig_m, r_f, ref_pt, None))

    delta_list = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
    for d_val in delta_list:
        _, mu_d, _ = black_litterman_iv(Sigma_iv, w_mkt, delta=d_val, tau=0.05, P=P, Q=Q)
        ref_d = np.array([float(-np.min(mu_d) + 0.02), float(np.max(np.diag(Sigma_iv)) + 0.02)])
        tasks.append(("delta", str(d_val), mu_d, Sigma_iv, r_f, ref_d, None))

    tau_list = [0.01, 0.05, 0.10, 0.25]
    for t_val in tau_list:
        _, mu_t, _ = black_litterman_iv(Sigma_iv, w_mkt, delta=2.5, tau=t_val, P=P, Q=Q)
        ref_t = np.array([float(-np.min(mu_t) + 0.02), float(np.max(np.diag(Sigma_iv)) + 0.02)])
        tasks.append(("tau", str(t_val), mu_t, Sigma_iv, r_f, ref_t, None))

    tasks.append(("card_u", "Unconstrained", mu_bl_iv, Sigma_iv, r_f, ref_point, None))
    for K in [3, 5, 8, 10, 15, 20]:
        tasks.append(("card", f"K={K}", mu_bl_iv, Sigma_iv, r_f, ref_point, (K, 0.05, 1.0)))

    ablation_curves = {}
    ablation_weights = {}
    ablation_best_pt = {}
    delta_curves = {}
    delta_best_pt = {}
    tau_curves = {}
    card_curves = {}
    profiles_w = {}
    profiles_pts = {}

    workers = min(len(tasks), max(2, (os.cpu_count() or 4) - 1))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for kind, key, pts, w_best, best_pt, extra_out in ex.map(_worker_curve, tasks):
            if kind == "ablation":
                ablation_curves[key] = pts
                ablation_weights[key] = w_best
                ablation_best_pt[key] = best_pt
                if "profilesW" in extra_out:
                    profiles_w = extra_out["profilesW"]
                    profiles_pts = extra_out["profilesPts"]
            elif kind == "delta":
                delta_curves[key] = pts
                delta_best_pt[key] = best_pt
            elif kind == "tau":
                tau_curves[key] = pts
            elif kind in ("card_u", "card"):
                card_curves[key] = pts

    df_abl_sum = pd.read_csv(CSV_RESULTS_DIR / "q1_model_ablation_summary.csv")
    df_sens_sum = pd.read_csv(CSV_RESULTS_DIR / "q1_sensitivity_analysis.csv")
    df_card_sum = pd.read_csv(CSV_RESULTS_DIR / "q1_cardinality_constraints.csv")
    df_prof_sum = pd.read_csv(CSV_RESULTS_DIR / "q1_investor_risk_profiles.csv")

    # Prepare exact horizontal stacked bar segments for Investor Risk Profiles (matching >= 2% rule in q1_ablation_and_profiles.py)
    prof_order = ["Conservative (Min-Risk)", "Balanced (Max-Sharpe)", "Aggressive (Max-Return)"]
    w_mat = np.vstack([np.array(profiles_w[p], dtype=float) for p in prof_order])
    major_mask = np.max(w_mat, axis=0) >= 2.0
    major_tickers = [t for t, m in zip(tickers, major_mask) if m]
    major_w = w_mat[:, major_mask]
    others_w = np.sum(w_mat[:, ~major_mask], axis=1, keepdims=True)
    if np.any(others_w > 0.1):
        prof_bar_labels = major_tickers + ["Others"]
        prof_bar_mat = np.hstack([major_w, others_w])
    else:
        prof_bar_labels = major_tickers
        prof_bar_mat = major_w

    tab20_hex = [
        "#1f77b4", "#aec7e8", "#ff7f0e", "#ffbb78", "#2ca02c", "#98df8a", "#d62728", "#ff9896",
        "#9467bd", "#c5b0d5", "#8c564b", "#c49c94", "#e377c2", "#f7b6d2", "#7f7f7f", "#c7c7c7",
        "#bcbd22", "#dbdb8d", "#17becf", "#9edae5",
    ]
    prof_bar_colors = ["#bbbbbb" if lbl == "Others" else tab20_hex[j % 20] for j, lbl in enumerate(prof_bar_labels)]

    payload = {
        "tickers": tickers,
        "assets": assets_list,
        "slsqp": slsqp_pts,
        "cloud": cloud_pts,
        "compareStyles": compare_styles,
        "bench30Styles": bench30_styles,
        "pareto9": pareto_9,
        "conv30": conv30,
        "runs30Box": runs30_box,
        "vsMobpbo": vs_mobpbo,
        "friedman": {
            "algos": fried_algos_sorted,
            "cols": fried_cols,
            "matrix": fried_matrix,
            "cd": round(cd_val, 4),
            "byMetric": cd_by_metric,
        },
        "weights": {
            "labels": w_heat_labels,
            "heatmap": w_heat_rows,
            "boxplots": w_boxplots,
            "yUpper": y_upper_w,
        },
        "ablation": {
            "summary": df_abl_sum.to_dict(orient="records"),
            "curves": ablation_curves,
            "weights": ablation_weights,
            "bestPt": ablation_best_pt,
            "styles": {
                "Black-Litterman (BL-Hist)": {"color": "#ff7f0e", "ls": "dashdot", "marker": "^"},
                "BS Equilibrium (No BL)":    {"color": "#1f77b4", "ls": "dash",    "marker": "s"},
                "Proposed BSL":              {"color": "#d62728", "ls": "solid",   "marker": "*"},
            },
        },
        "sensitivity": {
            "summary": df_sens_sum.to_dict(orient="records"),
            "deltaCurves": delta_curves,
            "deltaBestPt": delta_best_pt,
            "deltaStyles": {
                "0.0": {"color": "#7f7f7f", "ls": "dot",     "marker": "v"},
                "0.5": {"color": "#8c564b", "ls": "dash",    "marker": "<"},
                "1.0": {"color": "#e377c2", "ls": "dashdot", "marker": ">"},
                "1.5": {"color": "#17becf", "ls": "dash",    "marker": "D"},
                "2.0": {"color": "#9467bd", "ls": "dashdot", "marker": "P"},
                "2.5": {"color": "#ff7f0e", "ls": "dash",    "marker": "h"},
                "3.0": {"color": "#1f77b4", "ls": "dashdot", "marker": "s"},
                "3.5": {"color": "#2ca02c", "ls": "dash",    "marker": "^"},
                "4.0": {"color": "#d62728", "ls": "solid",   "marker": "*"},
            },
            "tauCurves": tau_curves,
            "tauStyles": {
                "0.01": {"color": "#1f77b4", "ls": "dash",    "marker": "s"},
                "0.05": {"color": "#d62728", "ls": "solid",   "marker": "*"},
                "0.1":  {"color": "#2ca02c", "ls": "dashdot", "marker": "^"},
                "0.25": {"color": "#9467bd", "ls": "dot",     "marker": "D"},
            },
        },
        "cardinality": {
            "summary": df_card_sum.to_dict(orient="records"),
            "curves": card_curves,
            "styles": {
                "Unconstrained": {"color": "#111111", "ls": "solid",   "marker": "o", "label": "Unconstrained (BSL)"},
                "K=3":           {"color": "#d62728", "ls": "dash",    "marker": "*", "label": "K = 3, w_i >= 5%"},
                "K=5":           {"color": "#ff7f0e", "ls": "dashdot", "marker": "P", "label": "K = 5, w_i >= 5%"},
                "K=8":           {"color": "#1f77b4", "ls": "dash",    "marker": "s", "label": "K = 8, w_i >= 5%"},
                "K=10":          {"color": "#2ca02c", "ls": "dashdot", "marker": "^", "label": "K = 10, w_i >= 5%"},
                "K=15":          {"color": "#9467bd", "ls": "dash",    "marker": "D", "label": "K = 15, w_i >= 5%"},
                "K=20":          {"color": "#8c564b", "ls": "dot",     "marker": "v", "label": "K = 20, w_i >= 5%"},
            },
        },
        "profiles": {
            "summary": df_prof_sum.to_dict(orient="records"),
            "order": prof_order,
            "fullWeights": profiles_w,
            "paretoPts": profiles_pts,
            "barLabels": prof_bar_labels,
            "barColors": prof_bar_colors,
            "barMatrix": [[round(float(v), 2) for v in row] for row in prof_bar_mat],
        },
    }

    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    js_str = "window.RESULTS_DATA = " + json.dumps(payload, separators=(",", ":")) + ";\n"
    OUT_JS.write_text(js_str, encoding="utf-8")
    print(f"Exported {OUT_JS} ({OUT_JS.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
