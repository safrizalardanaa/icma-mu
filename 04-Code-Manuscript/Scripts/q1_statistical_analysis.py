import argparse
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, rankdata, studentized_range, wilcoxon

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from benchmark_30_runs import RUNNERS, load_state_pkl

PROJECT_ROOT = SCRIPT_DIR.parent
CSV_RESULTS_DIR = PROJECT_ROOT / "CSV" / "results"
FIGURES_DIR = PROJECT_ROOT / "Figures"
CACHE_DIR = PROJECT_ROOT / "Cache"


def vargha_delaney_a12(x: np.ndarray, y: np.ndarray, higher_is_better: bool = True) -> tuple[float, str]:
    """Menghitung Vargha-Delaney A12 effect size (probabilitas x lebih baik dari y)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    diff = x[:, None] - y[None, :]
    if higher_is_better:
        wins = np.sum(diff > 0)
    else:
        wins = np.sum(diff < 0)
    ties = np.sum(diff == 0)
    a12 = float((wins + 0.5 * ties) / (len(x) * len(y)))
    mag_val = abs(a12 - 0.5)
    if mag_val < 0.06:
        mag = "negligible"
    elif mag_val < 0.14:
        mag = "small"
    elif mag_val < 0.21:
        mag = "medium"
    else:
        mag = "large"
    return a12, mag


def holm_bonferroni(p_values: np.ndarray) -> np.ndarray:
    """Koreksi Holm-Bonferroni untuk multiple comparisons."""
    m = len(p_values)
    order = np.argsort(p_values)
    adj = np.empty(m, dtype=float)
    running_max = 0.0
    for k, idx in enumerate(order):
        val = min(1.0, (m - k) * p_values[idx])
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj


def plot_cd_diagram(
    avg_ranks: dict[str, float],
    cd: float,
    output_png: Path,
    metric_label: str,
) -> None:
    """Membuat Critical Difference (CD) Diagram standar Demšar (2006) untuk Friedman + Nemenyi."""
    output_png.parent.mkdir(parents=True, exist_ok=True)
    sorted_items = sorted(avg_ranks.items(), key=lambda kv: kv[1])
    names = [k for k, _ in sorted_items]
    ranks = [v for _, v in sorted_items]
    k = len(names)

    fig, ax = plt.subplots(figsize=(11.5, 4.8), dpi=300)
    ax.set_xlim(0.5, k + 0.5)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")

    # Axis line di atas (rank 1 di kanan sesuai konvensi Demšar, atau rank 1 di kiri agar intuitif -> gunakan rank 1 di kiri)
    y_axis = 0.78
    ax.hlines(y_axis, 1, k, color="#111111", linewidth=1.8)
    for r in range(1, k + 1):
        ax.vlines(r, y_axis - 0.025, y_axis + 0.025, color="#111111", linewidth=1.6)
        ax.text(r, y_axis + 0.045, str(r), ha="center", va="bottom", fontsize=17, color="#111111")

    # CD bar di atas axis
    cd_y = 0.92
    ax.hlines(cd_y, 1.0, min(k, 1.0 + cd), color="#d62728", linewidth=2.8)
    ax.vlines([1.0, min(k, 1.0 + cd)], cd_y - 0.02, cd_y + 0.02, color="#d62728", linewidth=2.2)
    ax.text(
        1.0 + min(k - 1.0, cd) / 2.0,
        cd_y + 0.03,
        f"CD = {cd:.2f} (Nemenyi, $\\alpha=0.05$)",
        ha="center",
        va="bottom",
        fontsize=16.5,
        color="#d62728",
        fontweight="bold",
    )

    # Bagi algoritma ke sisi kiri (terbaik) dan sisi kanan
    mid = (k + 1) // 2
    left_idx = list(range(mid))
    right_idx = list(range(mid, k))

    # Garis vertikal & label untuk sisi kiri
    for pos_i, idx in enumerate(left_idx):
        r = ranks[idx]
        name = names[idx]
        y_lvl = 0.52 - pos_i * 0.105
        is_prop = name == "MO-BPBO"
        col = "#d62728" if is_prop else "#111111"
        fw = "bold" if is_prop else "normal"
        ax.plot([r, r, 0.72], [y_axis, y_lvl, y_lvl], color=col, linewidth=1.8 if is_prop else 1.2)
        ax.text(0.68, y_lvl, f"{name} ({r:.2f})", ha="right", va="center", fontsize=16.5, color=col, fontweight=fw)

    # Garis vertikal & label untuk sisi kanan
    for pos_i, idx in enumerate(reversed(right_idx)):
        r = ranks[idx]
        name = names[idx]
        y_lvl = 0.52 - pos_i * 0.105
        is_prop = name == "MO-BPBO"
        col = "#d62728" if is_prop else "#111111"
        fw = "bold" if is_prop else "normal"
        ax.plot([r, r, k + 0.28], [y_axis, y_lvl, y_lvl], color=col, linewidth=1.8 if is_prop else 1.2)
        ax.text(k + 0.32, y_lvl, f"({r:.2f}) {name}", ha="left", va="center", fontsize=16.5, color=col, fontweight=fw)

    # Cari maximal cliques (grup algoritma yang tidak berbeda signifikan: r_j - r_i < CD)
    cliques = []
    for i in range(k):
        j = i
        while j + 1 < k and (ranks[j + 1] - ranks[i]) < cd:
            j += 1
        if j > i:
            # Cek apakah subset dari clique sebelumnya
            if not any(i >= c[0] and j <= c[1] for c in cliques):
                cliques.append((i, j))

    for c_idx, (i, j) in enumerate(cliques):
        bar_y = y_axis - 0.075 - c_idx * 0.042
        ax.hlines(bar_y, ranks[i] - 0.08, ranks[j] + 0.08, color="#111111", linewidth=3.6)

    ax.text((k + 1) / 2.0, 0.01, metric_label, ha="center", va="bottom", fontsize=17, color="#444444")
    plt.tight_layout()
    plt.savefig(output_png, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_friedman_heatmap(
    df_friedman: pd.DataFrame,
    std_ranks_by_metric: dict[str, dict[str, float]],
    output_png: Path,
) -> None:
    """Membuat heatmap rank Mean dan Std (10 kolom metrik + 1 kolom Overall Avg, urut terbaik di atas)."""
    output_png.parent.mkdir(parents=True, exist_ok=True)
    algos_raw = sorted(df_friedman["Algorithm"].unique())
    metrics_order = [
        ("final_SR", "Best SR"),
        ("final_HV", "HV"),
        ("IGD", "IGD"),
        ("Spacing", "Spacing"),
        ("runtime_sec", "Runtime"),
    ]

    # Hitung 10 kolom (Mean rank & Std rank untuk tiap metrik) + Overall Avg gabungan semuanya
    rank_dict: dict[str, list[float]] = {}
    for algo in algos_raw:
        vals = []
        for m_key, _ in metrics_order:
            sub = df_friedman[(df_friedman["Metric"] == m_key) & (df_friedman["Algorithm"] == algo)]
            vals.append(float(sub["Friedman_AvgRank"].iloc[0]))
            vals.append(float(std_ranks_by_metric[m_key][algo]))
        vals.append(float(np.mean(vals)))
        rank_dict[algo] = vals

    algos_sorted = sorted(algos_raw, key=lambda a: rank_dict[a][-1])
    mat = np.array([rank_dict[a] for a in algos_sorted], dtype=float)
    x_labels = []
    for _, m_name in metrics_order:
        x_labels.append(f"{m_name}\nMean")
        x_labels.append(f"{m_name}\nStd")
    x_labels.append("Overall\nAvg")

    fig, ax = plt.subplots(figsize=(16.8, 7.6), dpi=300)
    im = ax.imshow(mat, aspect="auto", cmap="YlOrRd_r", vmin=1.0, vmax=9.0)

    ax.set_xticks(range(len(x_labels)))
    ax.set_xticklabels(x_labels, fontsize=18.5)
    ax.set_yticks(range(len(algos_sorted)))
    ax.set_yticklabels(algos_sorted, fontsize=15.5)
    ax.set_xticks(np.arange(-0.5, mat.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-0.5, mat.shape[0], 1), minor=True)
    ax.grid(which="minor", color="black", linestyle="-", linewidth=1.0)
    ax.tick_params(which="minor", bottom=False, left=False)
    ax.axvline(len(x_labels) - 1.5, color="black", linewidth=2.5)

    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = mat[i, j]
            txt_color = "white" if val <= 3.8 else "#111111"
            ax.text(j, i, f"{val:.1f}", ha="center", va="center", fontsize=21, color=txt_color)

    cbar = plt.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label("Average Rank (Lower is Better)", fontsize=16)
    cbar.ax.tick_params(labelsize=14.5)

    plt.tight_layout()
    plt.savefig(output_png, dpi=300, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Analisis Statistik Lanjutan Q1: Holm-Bonferroni, A12, Friedman-Nemenyi CD.")
    parser.add_argument("--pkl-file", default=str(CACHE_DIR / "benchmark_30_runs_state.pkl"))
    args = parser.parse_args()

    state = load_state_pkl(args.pkl_file)
    df_runs = state["df_runs"]
    algos = sorted(RUNNERS.keys())
    k = len(algos)
    n_runs = int(df_runs["run"].nunique())

    # q_alpha untuk Nemenyi test: studentized_range.ppf(1 - alpha, k, inf) / sqrt(2)
    q_alpha = float(studentized_range.ppf(0.95, k, np.inf) / np.sqrt(2.0))
    cd_nemenyi = q_alpha * np.sqrt(k * (k + 1) / (6.0 * n_runs))

    metrics_spec = [
        ("final_SR", True, "Best Sharpe Ratio", "CD Best Sharpe Ratio.png"),
        ("final_HV", True, "Hypervolume (HV)", "CD Hypervolume.png"),
        ("IGD", False, "Inverted Generational Distance (IGD)", "CD IGD.png"),
        ("Spacing", False, "Schott's Spacing (SP)", "CD Spacing.png"),
        ("runtime_sec", False, "Runtime (seconds)", "CD Runtime.png"),
    ]

    cd_dir = FIGURES_DIR / "Critical Difference Diagrams"
    CSV_RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_pairs = []
    all_friedman = []
    std_ranks_by_metric: dict[str, dict[str, float]] = {}

    for metric, higher_better, label, png_name in metrics_spec:
        pivot = df_runs.pivot(index="run", columns="algorithm", values=metric)[algos]
        data_mat = pivot.to_numpy(dtype=float)

        # Friedman test & per-run ranks
        f_stat, f_p = friedmanchisquare(*[data_mat[:, j] for j in range(k)])
        std_vals = np.std(data_mat, axis=0, ddof=1)
        std_r = rankdata(std_vals, method="average")
        std_ranks_by_metric[metric] = {algos[j_idx]: float(std_r[j_idx]) for j_idx in range(k)}
        rank_mat = np.zeros_like(data_mat)
        for i in range(n_runs):
            vals = -data_mat[i] if higher_better else data_mat[i]
            rank_mat[i] = rankdata(vals, method="average")
        avg_ranks = {algos[j]: float(np.mean(rank_mat[:, j])) for j in range(k)}

        for a in algos:
            all_friedman.append(
                {
                    "Metric": metric,
                    "Algorithm": a,
                    "Mean": round(float(pivot[a].mean()), 6),
                    "Median": round(float(pivot[a].median()), 6),
                    "Std": round(float(pivot[a].std(ddof=1)), 6),
                    "IQR": round(float(np.percentile(pivot[a], 75) - np.percentile(pivot[a], 25)), 6),
                    "Friedman_AvgRank": round(avg_ranks[a], 4),
                    "Friedman_Chi2": round(float(f_stat), 4),
                    "Friedman_p": float(f_p),
                    "Nemenyi_CD_0.05": round(cd_nemenyi, 4),
                }
            )

        # Pairwise Wilcoxon + Holm-Bonferroni + Vargha-Delaney A12
        metric_rows = []
        raw_ps = []
        for i in range(k):
            for j in range(i + 1, k):
                a1, a2 = algos[i], algos[j]
                x = pivot[a1].to_numpy()
                y = pivot[a2].to_numpy()
                if np.allclose(x, y):
                    stat, p_raw = 0.0, 1.0
                else:
                    stat, p_raw = wilcoxon(x, y, zero_method="wilcox")
                a12, mag = vargha_delaney_a12(x, y, higher_is_better=higher_better)
                raw_ps.append(float(p_raw))
                metric_rows.append(
                    {
                        "Metric": metric,
                        "Algo_A": a1,
                        "Algo_B": a2,
                        "Mean_A": round(float(np.mean(x)), 6),
                        "Mean_B": round(float(np.mean(y)), 6),
                        "Wilcoxon_Stat": round(float(stat), 4),
                        "p_raw": float(p_raw),
                        "A12_A_over_B": round(a12, 4),
                        "Effect_Size": mag,
                    }
                )

        p_holm = holm_bonferroni(np.array(raw_ps, dtype=float))
        for row, ph in zip(metric_rows, p_holm):
            row["p_holm"] = float(ph)
            row["Sig_Holm_0.05"] = bool(ph < 0.05)
            all_pairs.append(row)

        plot_cd_diagram(avg_ranks, cd_nemenyi, cd_dir / png_name, label)

    df_friedman = pd.DataFrame(all_friedman)
    df_pairs = pd.DataFrame(all_pairs)

    friedman_csv = CSV_RESULTS_DIR / "q1_friedman_nemenyi_ranks.csv"
    pairs_csv = CSV_RESULTS_DIR / "q1_wilcoxon_holm_a12.csv"
    heatmap_png = FIGURES_DIR / "Friedman Average Ranks Heatmap.png"
    df_friedman.to_csv(friedman_csv, index=False)
    df_pairs.to_csv(pairs_csv, index=False)
    plot_friedman_heatmap(df_friedman, std_ranks_by_metric, heatmap_png)

    print(f"Nemenyi Critical Difference (k={k}, N={n_runs}, alpha=0.05): CD = {cd_nemenyi:.4f}\n")
    for metric, _, label, _ in metrics_spec:
        sub = df_friedman[df_friedman["Metric"] == metric].sort_values("Friedman_AvgRank")
        print(f"=== {label} (Friedman Chi2={sub['Friedman_Chi2'].iloc[0]:.2f}, p={sub['Friedman_p'].iloc[0]:.3e}) ===")
        print(sub[["Algorithm", "Mean", "Std", "Friedman_AvgRank"]].to_string(index=False))
        print()

    print("Output tersimpan ke:")
    print(f"- {friedman_csv}")
    print(f"- {pairs_csv}")
    print(f"- {cd_dir} (5 CD Diagrams)")


if __name__ == "__main__":
    main()
