from pathlib import Path
import pickle
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon
import numpy as np
import pandas as pd
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


def compute_overall_ranks() -> list[tuple[str, float]]:
    """Compute the exact 10-column (Mean + Std) combined overall average rank matching Figure 3."""
    df_f = pd.read_csv(CSV_RESULTS_DIR / "q1_friedman_nemenyi_ranks.csv")
    with open(CACHE_DIR / "benchmark_30_runs_state.pkl", "rb") as f:
        state = pickle.load(f)
    df_runs = state["df_runs"]

    metrics = ["final_SR", "final_HV", "IGD", "Spacing", "runtime_sec"]
    algos = sorted(df_f["Algorithm"].unique())

    std_ranks: dict[str, dict[str, float]] = {}
    for m_key in metrics:
        stds = {a: float(df_runs[df_runs["algorithm"] == a][m_key].std(ddof=1)) for a in algos}
        s_ser = pd.Series(stds).rank(ascending=True, method="average")
        std_ranks[m_key] = {a: float(s_ser[a]) for a in algos}

    overall = []
    for algo in algos:
        vals = []
        for m_key in metrics:
            sub = df_f[(df_f["Metric"] == m_key) & (df_f["Algorithm"] == algo)]
            vals.append(float(sub["Friedman_AvgRank"].iloc[0]))
            vals.append(float(std_ranks[m_key][algo]))
        overall.append((algo, float(np.mean(vals))))
    overall.sort(key=lambda x: x[1])
    return overall


def draw_box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    facecolor: str,
    edgecolor: str,
    lw: float = 1.2,
    rounding: float = 0.012,
    zorder: int = 2,
    alpha: float = 1.0,
):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.0,rounding_size={rounding}",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=lw,
        alpha=alpha,
        zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def draw_arrow(
    ax,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    color: str = "#334155",
    lw: float = 1.6,
    ms: float = 11,
    zorder: int = 5,
):
    arr = FancyArrowPatch(
        (x0, y0),
        (x1, y1),
        arrowstyle="-|>,head_length=0.55,head_width=0.35",
        color=color,
        linewidth=lw,
        mutation_scale=ms,
        zorder=zorder,
    )
    ax.add_patch(arr)
    return arr


def draw_chevron(ax, cx: float, cy: float, w: float = 0.017, h: float = 0.055, color: str = "#1E3A5F"):
    pts = [
        (cx - w * 0.55, cy + h * 0.5),
        (cx + w * 0.05, cy + h * 0.5),
        (cx + w * 0.65, cy),
        (cx + w * 0.05, cy - h * 0.5),
        (cx - w * 0.55, cy - h * 0.5),
        (cx + w * 0.05, cy),
    ]
    poly = Polygon(pts, closed=True, facecolor=color, edgecolor="none", zorder=6)
    ax.add_patch(poly)


def build_graphical_abstract():
    # Configure 100% Calibri typography (including mathtext subscripts/superscripts)
    plt.rcParams["font.family"] = "Calibri"
    plt.rcParams["font.sans-serif"] = ["Calibri"]
    plt.rcParams["mathtext.fontset"] = "custom"
    plt.rcParams["mathtext.rm"] = "Calibri"
    plt.rcParams["mathtext.it"] = "Calibri:italic"
    plt.rcParams["mathtext.bf"] = "Calibri:bold"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["svg.fonttype"] = "none"

    # 11.0 x 5.6 inches at 300 DPI => 3300 x 1680 px (exact 3x of minimum 1100 x 560 px)
    fig = plt.figure(figsize=(11.0, 5.6), dpi=300, facecolor="#FFFFFF")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")

    # ------------------------------------------------------------------
    # TOP TITLE BANNER
    # ------------------------------------------------------------------
    draw_box(ax, 0.012, 0.862, 0.976, 0.120, facecolor="#0F2942", edgecolor="#0F2942", lw=0, rounding=0.014, zorder=2)
    ax.text(
        0.500,
        0.942,
        "Multi-Objective Birds of Prey-Based Optimization for Black–Scholes–Litterman Portfolio Allocation",
        ha="center",
        va="center",
        fontsize=15.0,
        fontweight="bold",
        color="#FFFFFF",
        zorder=3,
    )
    ax.text(
        0.500,
        0.892,
        "Option-Implied Volatility Covariance  •  22 FTSE 100 Equities  •  30-Run Statistical Benchmark (1,000 Generations)",
        ha="center",
        va="center",
        fontsize=10.4,
        color="#BAE6FD",
        zorder=3,
    )

    # ------------------------------------------------------------------
    # THREE MAIN PANEL CONTAINERS
    # ------------------------------------------------------------------
    p1_x, p1_w = 0.012, 0.305
    p2_x, p2_w = 0.347, 0.306
    p3_x, p3_w = 0.683, 0.305
    p_y, p_h = 0.025, 0.815

    draw_box(ax, p1_x, p_y, p1_w, p_h, facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.2, rounding=0.014, zorder=1)
    draw_box(ax, p2_x, p_y, p2_w, p_h, facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.2, rounding=0.014, zorder=1)
    draw_box(ax, p3_x, p_y, p3_w, p_h, facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.2, rounding=0.014, zorder=1)

    hdr_h = 0.068
    hdr_y = p_y + p_h - hdr_h
    draw_box(ax, p1_x, hdr_y, p1_w, hdr_h, facecolor="#1D4ED8", edgecolor="#1D4ED8", lw=0, rounding=0.012, zorder=2)
    draw_box(ax, p2_x, hdr_y, p2_w, hdr_h, facecolor="#0F766E", edgecolor="#0F766E", lw=0, rounding=0.012, zorder=2)
    draw_box(ax, p3_x, hdr_y, p3_w, hdr_h, facecolor="#B91C1C", edgecolor="#B91C1C", lw=0, rounding=0.012, zorder=2)

    ax.text(p1_x + p1_w / 2, hdr_y + hdr_h / 2, "1. Market-Implied BSL Framework", ha="center", va="center", fontsize=12.0, fontweight="bold", color="#FFFFFF", zorder=3)
    ax.text(p2_x + p2_w / 2, hdr_y + hdr_h / 2, "2. MO-BPBO Engine & Ranking", ha="center", va="center", fontsize=12.0, fontweight="bold", color="#FFFFFF", zorder=3)
    ax.text(p3_x + p3_w / 2, hdr_y + hdr_h / 2, "3. Efficient Frontier & Outcomes", ha="center", va="center", fontsize=12.0, fontweight="bold", color="#FFFFFF", zorder=3)

    draw_chevron(ax, 0.332, 0.43, w=0.016, h=0.062, color="#1D4ED8")
    draw_chevron(ax, 0.668, 0.43, w=0.016, h=0.062, color="#0F766E")

    # ==================================================================
    # PANEL 1: MULTIDIMENSIONAL BSL MODEL SCHEMATIC
    # ==================================================================
    pad1 = 0.014
    in_w = (p1_w - 3 * pad1) / 2
    in_y, in_h = 0.618, 0.132

    draw_box(ax, p1_x + pad1, in_y, in_w, in_h, facecolor="#EFF6FF", edgecolor="#60A5FA", lw=1.1, rounding=0.010, zorder=3)
    ax.text(p1_x + pad1 + in_w / 2, in_y + 0.097, "Options Market (BS)", ha="center", va="center", fontsize=9.8, fontweight="bold", color="#1E3A8A", zorder=4)
    ax.text(p1_x + pad1 + in_w / 2, in_y + 0.045, r"Implied Volatility $\sigma_{\mathrm{IV}}$" + "\n22 FTSE 100 Stocks", ha="center", va="center", fontsize=8.8, color="#1E293B", zorder=4)

    in2_x = p1_x + 2 * pad1 + in_w
    draw_box(ax, in2_x, in_y, in_w, in_h, facecolor="#EFF6FF", edgecolor="#60A5FA", lw=1.1, rounding=0.010, zorder=3)
    ax.text(in2_x + in_w / 2, in_y + 0.097, "Equity History", ha="center", va="center", fontsize=9.8, fontweight="bold", color="#1E3A8A", zorder=4)
    ax.text(in2_x + in_w / 2, in_y + 0.045, r"Correlations $\mathbf{R}$ ($\rho_{ij}$)" + "\n" + r"Market Weights $\mathbf{w}^*$", ha="center", va="center", fontsize=8.8, color="#1E293B", zorder=4)

    cov_y, cov_h = 0.448, 0.116
    draw_box(ax, p1_x + pad1, cov_y, p1_w - 2 * pad1, cov_h, facecolor="#FFFFFF", edgecolor="#3B82F6", lw=1.2, rounding=0.010, zorder=3)
    ax.text(p1_x + p1_w / 2, cov_y + 0.083, "Implied-Volatility Covariance Matrix", ha="center", va="center", fontsize=10.2, fontweight="bold", color="#1D4ED8", zorder=4)
    ax.text(
        p1_x + p1_w / 2,
        cov_y + 0.036,
        r"$\mathbf{\Sigma}_{\mathrm{IV}} = \mathrm{diag}(\sigma_{\mathrm{IV}})\,\mathbf{R}\,\mathrm{diag}(\sigma_{\mathrm{IV}})$   →   Prior $\mathbf{\pi}_{\mathrm{IV}} = \delta \mathbf{\Sigma}_{\mathrm{IV}} \mathbf{w}^*$",
        ha="center",
        va="center",
        fontsize=8.9,
        color="#0F172A",
        zorder=4,
    )

    draw_arrow(ax, p1_x + pad1 + in_w / 2, in_y - 0.004, p1_x + pad1 + in_w / 2, cov_y + cov_h + 0.004, color="#2563EB", lw=1.5)
    draw_arrow(ax, in2_x + in_w / 2, in_y - 0.004, in2_x + in_w / 2, cov_y + cov_h + 0.004, color="#2563EB", lw=1.5)

    bl_y, bl_h = 0.266, 0.128
    draw_box(ax, p1_x + pad1, bl_y, p1_w - 2 * pad1, bl_h, facecolor="#FFFFFF", edgecolor="#3B82F6", lw=1.2, rounding=0.010, zorder=3)
    ax.text(p1_x + p1_w / 2, bl_y + 0.097, "Black–Litterman Posterior Fusion", ha="center", va="center", fontsize=10.2, fontweight="bold", color="#1D4ED8", zorder=4)
    ax.text(
        p1_x + p1_w / 2,
        bl_y + 0.058,
        r"Equilibrium Prior ($\mathbf{\pi}_{\mathrm{IV}}, \tau\mathbf{\Sigma}_{\mathrm{IV}}$)  +  Investor Views ($\mathbf{P}, \mathbf{Q}, \mathbf{\Omega}$)",
        ha="center",
        va="center",
        fontsize=8.5,
        color="#334155",
        zorder=4,
    )
    draw_box(ax, p1_x + 0.032, bl_y + 0.012, p1_w - 0.064, 0.031, facecolor="#DBEAFE", edgecolor="#93C5FD", lw=0.8, rounding=0.006, zorder=4)
    ax.text(
        p1_x + p1_w / 2,
        bl_y + 0.0275,
        r"Posterior Expected Return Vector  $\mathbf{\mu}_{\mathrm{BSL}}$",
        ha="center",
        va="center",
        fontsize=9.1,
        fontweight="bold",
        color="#1E3A8A",
        zorder=5,
    )

    draw_arrow(ax, p1_x + p1_w / 2, cov_y - 0.004, p1_x + p1_w / 2, bl_y + bl_h + 0.004, color="#2563EB", lw=1.6)

    mo_y, mo_h = 0.045, 0.166
    draw_box(ax, p1_x + pad1, mo_y, p1_w - 2 * pad1, mo_h, facecolor="#0F2942", edgecolor="#0F2942", lw=1.2, rounding=0.010, zorder=3)
    ax.text(p1_x + p1_w / 2, mo_y + 0.136, "Bi-Objective Portfolio Optimization", ha="center", va="center", fontsize=10.3, fontweight="bold", color="#FFFFFF", zorder=4)
    ax.text(p1_x + p1_w / 2, mo_y + 0.092, r"Maximize Return:   $\mathbf{w}^T \mathbf{\mu}_{\mathrm{BSL}}$", ha="center", va="center", fontsize=9.8, fontweight="bold", color="#7DD3FC", zorder=4)
    ax.text(p1_x + p1_w / 2, mo_y + 0.056, r"Minimize Variance:   $\mathbf{w}^T \mathbf{\Sigma}_{\mathrm{IV}} \mathbf{w}$", ha="center", va="center", fontsize=9.8, fontweight="bold", color="#FCA5A5", zorder=4)
    ax.text(p1_x + p1_w / 2, mo_y + 0.020, r"s.t.  $\sum w_i = 1,\; w_i \geq 0$   (+ Cardinality $K$, Floor $\geq 5\%$)", ha="center", va="center", fontsize=8.4, color="#E2E8F0", zorder=4)

    draw_arrow(ax, p1_x + p1_w / 2, bl_y - 0.004, p1_x + p1_w / 2, mo_y + mo_h + 0.004, color="#0F2942", lw=1.6)

    # ==================================================================
    # PANEL 2: MO-BPBO ENGINE + REAL OVERALL RANK BENCHMARK
    # ==================================================================
    pad2 = 0.014
    eng_y, eng_h = 0.465, 0.289
    draw_box(ax, p2_x + pad2, eng_y, p2_w - 2 * pad2, eng_h, facecolor="#F0FDFA", edgecolor="#5EEAD4", lw=1.1, rounding=0.010, zorder=2)
    ax.text(p2_x + p2_w / 2, eng_y + eng_h - 0.023, "MO-BPBO Evolutionary Search Cycle", ha="center", va="center", fontsize=10.2, fontweight="bold", color="#115E59", zorder=3)

    s1_y, s1_h = eng_y + 0.193, 0.056
    draw_box(ax, p2_x + pad2 + 0.010, s1_y, p2_w - 2 * pad2 - 0.020, s1_h, facecolor="#FFFFFF", edgecolor="#0D9488", lw=1.0, rounding=0.008, zorder=3)
    ax.text(p2_x + p2_w / 2, s1_y + 0.036, "Pareto Ranking & Crowding Distance", ha="center", va="center", fontsize=9.3, fontweight="bold", color="#0F766E", zorder=4)
    ax.text(p2_x + p2_w / 2, s1_y + 0.014, "Density-aware prey & leader selection", ha="center", va="center", fontsize=8.3, color="#334155", zorder=4)

    op_top = eng_y + 0.124
    op_bot = eng_y + 0.080
    op_h = 0.036
    op_gap = 0.008
    op_w = (p2_w - 2 * pad2 - 0.020 - op_gap) / 2
    op_x1 = p2_x + pad2 + 0.010
    op_x2 = op_x1 + op_w + op_gap

    operators = [
        (op_x1, op_top, "Individual Hunting", "#CCFBF1", "#0F766E"),
        (op_x2, op_top, "Cooperative Hunting", "#CCFBF1", "#0F766E"),
        (op_x1, op_bot, "Competition", "#99F6E4", "#115E59"),
        (op_x2, op_bot, "Relocation", "#99F6E4", "#115E59"),
    ]
    for ox, oy, olabel, oface, ocol in operators:
        draw_box(ax, ox, oy, op_w, op_h, facecolor=oface, edgecolor="#14B8A6", lw=0.85, rounding=0.006, zorder=3)
        ax.text(ox + op_w / 2, oy + op_h / 2, olabel, ha="center", va="center", fontsize=8.8, fontweight="bold", color=ocol, zorder=4)

    s3_y, s3_h = eng_y + 0.012, 0.048
    draw_box(ax, p2_x + pad2 + 0.010, s3_y, p2_w - 2 * pad2 - 0.020, s3_h, facecolor="#0F766E", edgecolor="#0F766E", lw=1.0, rounding=0.008, zorder=3)
    ax.text(p2_x + p2_w / 2, s3_y + 0.024, "Simplex Weight Repair  +  Elitist Pareto Archive", ha="center", va="center", fontsize=9.0, fontweight="bold", color="#FFFFFF", zorder=4)

    draw_arrow(ax, p2_x + p2_w / 2, s1_y - 0.002, p2_x + p2_w / 2, op_top + op_h + 0.002, color="#0F766E", lw=1.4, ms=9)
    draw_arrow(ax, p2_x + p2_w / 2, op_bot - 0.002, p2_x + p2_w / 2, s3_y + s3_h + 0.002, color="#0F766E", lw=1.4, ms=9)

    # Bottom Real Data Plot: Overall Combined Rank (30 Runs, 10 Mean+Std Metrics)
    overall_ranks = compute_overall_ranks()
    algos_ordered = [a for a, _ in overall_ranks][::-1]
    ranks_ordered = [r for _, r in overall_ranks][::-1]

    draw_box(ax, p2_x + pad2, 0.045, p2_w - 2 * pad2, 0.405, facecolor="#FFFFFF", edgecolor="#CBD5E1", lw=1.0, rounding=0.010, zorder=2)
    ax.text(p2_x + p2_w / 2, 0.431, "30-Run Overall Friedman Rank (Mean & Std)", ha="center", va="center", fontsize=9.8, fontweight="bold", color="#0F2942", zorder=3)

    # Positioned cleanly above the bottom highlight pill so x-axis label has zero overlap
    ax_bar = fig.add_axes([p2_x + 0.072, 0.148, p2_w - 0.105, 0.262])
    colors_bar = ["#0F766E" if a == "MO-BPBO" else "#94A3B8" for a in algos_ordered]
    edge_bar = ["#042F2E" if a == "MO-BPBO" else "#64748B" for a in algos_ordered]
    bars = ax_bar.barh(range(len(algos_ordered)), ranks_ordered, color=colors_bar, edgecolor=edge_bar, linewidth=0.7, height=0.68)

    ax_bar.set_yticks(range(len(algos_ordered)))
    ax_bar.set_yticklabels(algos_ordered, fontsize=8.3)
    for tick_lbl, algo_name in zip(ax_bar.get_yticklabels(), algos_ordered):
        if algo_name == "MO-BPBO":
            tick_lbl.set_fontweight("bold")
            tick_lbl.set_color("#0F766E")
        else:
            tick_lbl.set_color("#334155")

    ax_bar.set_xlim(0, 8.4)
    ax_bar.set_xticks([0, 2, 4, 6, 8])
    ax_bar.tick_params(axis="x", labelsize=8.1, colors="#334155", pad=1.5)
    ax_bar.tick_params(axis="y", length=0, pad=3)
    ax_bar.set_xlabel("Overall Average Rank (Lower is Better)", fontsize=8.5, color="#1E293B", labelpad=2)
    ax_bar.grid(axis="x", linestyle=":", alpha=0.55, color="#94A3B8")
    ax_bar.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax_bar.spines[spine].set_visible(False)
    for spine in ["bottom", "left"]:
        ax_bar.spines[spine].set_color("#94A3B8")
        ax_bar.spines[spine].set_linewidth(0.8)

    for bar, r_val, algo_name in zip(bars, ranks_ordered, algos_ordered):
        is_top = algo_name == "MO-BPBO"
        ax_bar.text(
            r_val + 0.14,
            bar.get_y() + bar.get_height() / 2,
            f"{r_val:.1f}" + ("  (#1)" if is_top else ""),
            va="center",
            ha="left",
            fontsize=8.3 if is_top else 7.9,
            fontweight="bold" if is_top else "normal",
            color="#0F766E" if is_top else "#334155",
        )

    draw_box(ax, p2_x + pad2 + 0.008, 0.054, p2_w - 2 * pad2 - 0.016, 0.032, facecolor="#CCFBF1", edgecolor="#5EEAD4", lw=0.8, rounding=0.006, zorder=3)
    ax.text(
        p2_x + p2_w / 2,
        0.070,
        "Top Clique (SR, HV, IGD)  •  2.6× Faster than MOEA/D",
        ha="center",
        va="center",
        fontsize=8.4,
        fontweight="bold",
        color="#115E59",
        zorder=4,
    )

    # ==================================================================
    # PANEL 3: REAL PARETO FRONTIER + KEY QUANTITATIVE TAKEAWAYS
    # ==================================================================
    pad3 = 0.014
    draw_box(ax, p3_x + pad3, 0.355, p3_w - 2 * pad3, 0.400, facecolor="#FFFFFF", edgecolor="#CBD5E1", lw=1.0, rounding=0.010, zorder=2)
    ax.text(p3_x + p3_w / 2, 0.735, "BSL Pareto Frontier & Investor Profiles", ha="center", va="center", fontsize=9.8, fontweight="bold", color="#0F2942", zorder=3)

    df_slsqp = pd.read_csv(CSV_DATA_DIR / "ftse100_slsqp_pareto_front.csv").sort_values("portfolioVolatility")
    df_fronts = pd.read_csv(CSV_RESULTS_DIR / "single_run_pareto_fronts.csv")
    df_bpbo = df_fronts[df_fronts["algorithm"] == "MO-BPBO"].sort_values("portfolioVolatility")
    df_assets = pd.read_csv(CSV_DATA_DIR / "ftse100_bl_iv_assets.csv")

    ax_pf = fig.add_axes([p3_x + 0.058, 0.422, p3_w - 0.082, 0.292])
    ax_pf.scatter(
        df_assets["sigma_IV_pct"],
        df_assets["mu_BL_IV_pct"],
        s=14,
        color="#CBD5E1",
        edgecolors="#64748B",
        linewidths=0.4,
        alpha=0.85,
        zorder=1,
        label="22 FTSE 100 Stocks",
    )
    ax_pf.plot(
        df_slsqp["portfolioVolatility"] * 100.0,
        df_slsqp["expectedReturn"] * 100.0,
        color="#0F172A",
        linewidth=2.2,
        linestyle="-",
        label="Exact SLSQP",
        zorder=2,
    )
    ax_pf.plot(
        df_bpbo["portfolioVolatility"] * 100.0,
        df_bpbo["expectedReturn"] * 100.0,
        color="#DC2626",
        linewidth=1.8,
        linestyle="--",
        label="MO-BPBO (BSL)",
        zorder=3,
    )

    profiles = [
        (12.80, 4.42, "#2563EB", "s", "Conservative\n(Min-Risk)", (10, -7)),
        (23.98, 9.95, "#D97706", "*", "Balanced\n(Max-SR = 0.248)", (7, -27)),
        (43.17, 11.96, "#B91C1C", "D", "Aggressive\n(Max-Ret)", (-58, -25)),
    ]
    for vx, ry, pcol, pmk, plbl, offset in profiles:
        ax_pf.scatter(
            [vx],
            [ry],
            s=115 if pmk == "*" else 42,
            color=pcol,
            marker=pmk,
            edgecolors="#0F172A",
            linewidths=0.8,
            zorder=5,
        )
        ax_pf.annotate(
            plbl,
            (vx, ry),
            xytext=offset,
            textcoords="offset points",
            fontsize=7.6,
            fontweight="bold",
            color=pcol,
            bbox=dict(boxstyle="round,pad=0.16", fc="#FFFFFF", ec=pcol, lw=0.65, alpha=0.94),
            arrowprops=dict(arrowstyle="-", color=pcol, lw=0.75),
            zorder=6,
        )

    ax_pf.set_xlim(10.5, 45.8)
    ax_pf.set_ylim(2.2, 13.0)
    ax_pf.set_xlabel(r"Implied Volatility Risk $\sigma$ (%)", fontsize=8.6, color="#1E293B", labelpad=2)
    ax_pf.set_ylabel(r"Expected Return $\mu_{\mathrm{BSL}}$ (%)", fontsize=8.6, color="#1E293B", labelpad=2)
    ax_pf.tick_params(axis="both", labelsize=8.0, colors="#334155", pad=1.5)
    ax_pf.grid(True, linestyle=":", alpha=0.5, color="#94A3B8")
    ax_pf.legend(loc="lower right", frameon=True, fontsize=7.4, framealpha=0.92, handlelength=1.5, borderpad=0.3)
    for spine in ["top", "right"]:
        ax_pf.spines[spine].set_visible(False)
    for spine in ["bottom", "left"]:
        ax_pf.spines[spine].set_color("#94A3B8")
        ax_pf.spines[spine].set_linewidth(0.8)

    # Bottom 3 Compact KPI Outcome Cards inside Panel 3 (guaranteed fit with margins)
    card_w = p3_w - 2 * pad3
    card_h = 0.088
    card_gap = 0.013
    cards = [
        (
            0.045 + 2 * (card_h + card_gap),
            "#FEF2F2",
            "#FCA5A5",
            "#991B1B",
            "Model Ablation Superiority",
            "BSL SR = 0.248 > BL-Hist (0.215) & BS-Eq (0.193)  |  CVaR 2.50%",
        ),
        (
            0.045 + 1 * (card_h + card_gap),
            "#FFFBEB",
            "#FCD34D",
            "#92400E",
            "Parameter Sensitivity Robustness",
            r"Verified $\tau$-invariance  |  Monotonic SR & return growth ($\delta$ = 0 to 4)",
        ),
        (
            0.045,
            "#EFF6FF",
            "#93C5FD",
            "#1E3A8A",
            "Cardinality & Floor Sweet Spot",
            r"$K$ = 5 ($w_i \geq 5\%$): Peak SR = 0.249  |  Lower HHI (0.266 vs 0.309)",
        ),
    ]
    for cy, cface, cedge, ctitle_col, ctitle, cbody in cards:
        draw_box(ax, p3_x + pad3, cy, card_w, card_h, facecolor=cface, edgecolor=cedge, lw=1.0, rounding=0.008, zorder=3)
        ax.text(p3_x + pad3 + 0.010, cy + card_h * 0.68, ctitle, ha="left", va="center", fontsize=9.2, fontweight="bold", color=ctitle_col, zorder=4)
        ax.text(p3_x + pad3 + 0.010, cy + card_h * 0.27, cbody, ha="left", va="center", fontsize=7.6, color="#1E293B", zorder=4)

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    out_png = FIGURES_DIR / "Graphical Abstract.png"
    out_svg = FIGURES_DIR / "Graphical Abstract.svg"

    fig.savefig(out_png, dpi=300, facecolor="#FFFFFF")
    fig.savefig(out_svg, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)

    with Image.open(out_png) as im:
        w_px, h_px = im.size
        dpi_info = im.info.get("dpi")
    print(f"Saved PNG: {out_png} ({h_px} x {w_px} px [height x width], DPI={dpi_info})")
    print(f"Saved SVG: {out_svg}")


if __name__ == "__main__":
    build_graphical_abstract()
