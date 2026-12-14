import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.stats import norm

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"


def bs_call_price(S: float, K: float, T: float, r_f: float, q: float, sigma: float) -> float:
    """Eq. (3): Black-Scholes European call option price with continuous dividend yield q."""
    if T <= 0 or sigma <= 0:
        return max(S * np.exp(-q * max(T, 0.0)) - K * np.exp(-r_f * max(T, 0.0)), 0.0)
    sqrt_T = np.sqrt(T)
    d1 = (np.log(S / K) + (r_f - q + 0.5 * sigma**2) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T
    return float(S * np.exp(-q * T) * norm.cdf(d1) - K * np.exp(-r_f * T) * norm.cdf(d2))


def estimate_iv_bs(
    S: float, K: float, T: float, r_f: float, q: float, C_obs: float
) -> tuple[float, float]:
    """Eq. (4): Estimate implied volatility sigma_IV = argmin_{sigma > 0} [C^BS(sigma) - C^obs]^2."""
    def objective(sigma: float) -> float:
        diff = bs_call_price(S, K, T, r_f, q, sigma) - C_obs
        return diff * diff

    res = minimize_scalar(objective, bounds=(1e-4, 5.0), method="bounded")
    return float(res.x), float(res.fun)


def fetch_market_metadata(query_tickers: list[str]) -> pd.DataFrame:
    """Mengambil spot price S_i, dividend yield q_i, dan market cap untuk bobot w_mkt."""
    import yfinance as yf

    records = []
    for sym in query_tickers:
        try:
            tk = yf.Ticker(sym)
            fi = tk.fast_info
            spot = fi.get("lastPrice") or fi.get("previousClose")
            mkt_cap = fi.get("marketCap")
            info = tk.info or {}
            div_yield = info.get("dividendYield")
            # yfinance dividendYield kadang berbentuk persen (mis. 3.5) atau desimal (0.035)
            if div_yield is None:
                q = 0.0
            else:
                q = float(div_yield) / 100.0 if float(div_yield) > 0.25 else float(div_yield)
            if spot and float(spot) > 0:
                records.append(
                    {
                        "queryTicker": sym,
                        "spot": float(spot),
                        "marketCap": float(mkt_cap) if mkt_cap else np.nan,
                        "dividendYield": q,
                    }
                )
        except Exception:
            continue
    return pd.DataFrame(records)


def compute_iv_vector(
    options_csv: str = str(CSV_DATA_DIR / "ftse100_options.csv"),
    constituents_csv: str = str(CSV_DATA_DIR / "ftse100_constituents.csv"),
    r_f: float = 0.04,
    min_oi: int = 1,
    min_dte: int = 7,
) -> pd.DataFrame:
    """Menghitung vektor sigma_IV berdasarkan Eq. (3)-(4) dari opsi CALL near-ATM tiap saham."""
    df_opt = pd.read_csv(options_csv)
    df_const = pd.read_csv(constituents_csv)
    company_map = dict(zip(df_const["YahooTicker"], df_const["Company"]))

    # Ambil European CALL yang likuid (openInterest >= min_oi) dan memiliki harga observasi valid
    calls = df_opt[df_opt["optionType"] == "CALL"].copy()
    calls = calls.dropna(subset=["strike", "expirationDate", "openInterest"])
    calls = calls[calls["openInterest"] >= min_oi].copy()

    # Harga observasi C_obs: gunakan mid-price (bid+ask)/2 jika valid, fallback ke lastPrice
    bid = calls["bid"].fillna(0.0)
    ask = calls["ask"].fillna(0.0)
    mid = np.where((bid > 0) & (ask > 0) & (ask >= bid), 0.5 * (bid + ask), calls["lastPrice"])
    calls["C_obs"] = mid
    calls = calls[calls["C_obs"] > 0].copy()

    today = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    calls["exp_dt"] = pd.to_datetime(calls["expirationDate"])
    calls["dte"] = (calls["exp_dt"] - today).dt.days
    calls = calls[calls["dte"] >= min_dte].copy()

    query_tickers = sorted(calls["queryTicker"].unique().tolist())
    meta_df = fetch_market_metadata(query_tickers).set_index("queryTicker")

    rows = []
    for lse_ticker, df_stock in calls.groupby("lseTicker"):
        q_sym = df_stock["queryTicker"].iloc[0]
        if q_sym not in meta_df.index:
            continue

        S_i = float(meta_df.loc[q_sym, "spot"])
        q_i = float(meta_df.loc[q_sym, "dividendYield"])
        mkt_cap = meta_df.loc[q_sym, "marketCap"]

        # Pilih maturity terdekat (dte >= min_dte) dan strike terdekat ke S_i (ATM call)
        target_exp = df_stock.sort_values("dte")["expirationDate"].iloc[0]
        exp_df = df_stock[df_stock["expirationDate"] == target_exp].copy()
        exp_df["dist"] = (exp_df["strike"] - S_i).abs()
        atm_row = exp_df.sort_values("dist").iloc[0]

        K_i = float(atm_row["strike"])
        T_i = float(atm_row["dte"]) / 365.0
        C_obs = float(atm_row["C_obs"])

        # Selesaikan Eq. (4) untuk mendapatkan sigma_{i,IV}
        sigma_iv, sq_err = estimate_iv_bs(S_i, K_i, T_i, r_f, q_i, C_obs)
        c_bs = bs_call_price(S_i, K_i, T_i, r_f, q_i, sigma_iv)

        rows.append(
            {
                "lseTicker": lse_ticker,
                "queryTicker": q_sym,
                "company": company_map.get(lse_ticker, ""),
                "S": round(S_i, 4),
                "K": round(K_i, 4),
                "T_years": round(T_i, 6),
                "q": round(q_i, 6),
                "C_obs": round(C_obs, 4),
                "C_BS": round(c_bs, 4),
                "sqError": sq_err,
                "sigma_IV": sigma_iv,
                "marketCap": mkt_cap,
            }
        )

    res = pd.DataFrame(rows)
    # Isi marketCap yang hilang dengan median agar w_mkt valid dan sum(w_mkt) = 1
    if res["marketCap"].isna().any():
        res["marketCap"] = res["marketCap"].fillna(res["marketCap"].median())
    res["w_mkt"] = res["marketCap"] / res["marketCap"].sum()
    return res.reset_index(drop=True)


def build_iv_covariance(
    query_tickers: list[str], sigma_iv: np.ndarray, period: str = "1y"
) -> tuple[np.ndarray, np.ndarray]:
    """Eqs. (5)-(7): Menghitung matriks korelasi historis rho dan Sigma_IV = D_IV @ rho @ D_IV."""
    import yfinance as yf

    prices = yf.download(query_tickers, period=period, auto_adjust=True, progress=False)["Close"]
    if isinstance(prices, pd.Series):
        prices = prices.to_frame()
    prices = prices[query_tickers].dropna(how="all").ffill().dropna()
    returns = np.log(prices / prices.shift(1)).dropna()

    rho = returns.corr().loc[query_tickers, query_tickers].to_numpy(dtype=float)
    D_iv = np.diag(sigma_iv)
    Sigma_iv = D_iv @ rho @ D_iv

    # Pastikan simetris & cek positive semidefinite (Eq. 7)
    Sigma_iv = 0.5 * (Sigma_iv + Sigma_iv.T)
    min_eig = float(np.min(np.linalg.eigvalsh(Sigma_iv)))
    if min_eig < -1e-10:
        raise ValueError(f"Sigma_IV tidak PSD (min eigenvalue = {min_eig:.3e})")
    return rho, Sigma_iv


def black_litterman_iv(
    Sigma_iv: np.ndarray,
    w_mkt: np.ndarray,
    delta: float = 2.5,
    tau: float = 0.05,
    P: np.ndarray | None = None,
    Q: np.ndarray | None = None,
    Omega: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Eqs. (8)-(11): Menghitung pi_IV, M_{BL-IV}, dan mu_{BL-IV}."""
    pi_iv = delta * (Sigma_iv @ w_mkt)

    if P is None or Q is None:
        return pi_iv, pi_iv.copy(), tau * Sigma_iv

    tau_Sigma = tau * Sigma_iv
    if Omega is None:
        # He & Litterman: Omega = diag(P * (tau * Sigma_IV) * P^T)
        Omega = np.diag(np.diag(P @ tau_Sigma @ P.T))

    inv_tau_Sigma = np.linalg.inv(tau_Sigma)
    inv_Omega = np.linalg.inv(Omega)

    M_bl_iv = np.linalg.inv(inv_tau_Sigma + P.T @ inv_Omega @ P)
    mu_bl_iv = M_bl_iv @ (inv_tau_Sigma @ pi_iv + P.T @ inv_Omega @ Q)
    return pi_iv, mu_bl_iv, M_bl_iv


def solve_moop_pareto(
    mu_bl_iv: np.ndarray, Sigma_iv: np.ndarray, r_f: float = 0.04, n_points: int = 25
) -> tuple[pd.DataFrame, dict]:
    """Eq. (12): Menyelesaikan MOOP min_{w in W} [-w^T mu_{BL-IV}, w^T Sigma_IV w]^T."""
    n = len(mu_bl_iv)
    w0 = np.full(n, 1.0 / n)
    bounds = [(0.0, 1.0)] * n
    budget_con = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}

    # 1. Portofolio Minimum Variance
    res_min_var = minimize(
        lambda w: float(w @ Sigma_iv @ w),
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=[budget_con],
    )
    w_min_var = res_min_var.x
    ret_min_var = float(w_min_var @ mu_bl_iv)

    # 2. Portofolio Maximum Return (single asset max mu)
    ret_max = float(np.max(mu_bl_iv))

    # 3. Portofolio Maximum Sharpe Ratio
    res_sharpe = minimize(
        lambda w: -(float(w @ mu_bl_iv) - r_f) / np.sqrt(max(float(w @ Sigma_iv @ w), 1e-12)),
        w0,
        method="SLSQP",
        bounds=bounds,
        constraints=[budget_con],
    )
    w_sharpe = res_sharpe.x

    # 4. Pareto Front via epsilon-constraint pada target return
    target_returns = np.linspace(ret_min_var, ret_max, n_points)
    pareto_rows = []
    for target_r in target_returns:
        cons = [
            budget_con,
            {"type": "eq", "fun": lambda w, tr=target_r: float(w @ mu_bl_iv) - tr},
        ]
        res = minimize(
            lambda w: float(w @ Sigma_iv @ w),
            w0,
            method="SLSQP",
            bounds=bounds,
            constraints=cons,
        )
        if res.success:
            w_opt = res.x
            var_p = float(w_opt @ Sigma_iv @ w_opt)
            vol_p = float(np.sqrt(max(var_p, 0.0)))
            ret_p = float(w_opt @ mu_bl_iv)
            pareto_rows.append(
                {
                    "expectedReturn": ret_p,
                    "portfolioVariance": var_p,
                    "portfolioVolatility": vol_p,
                    "sharpeRatio": (ret_p - r_f) / vol_p if vol_p > 0 else np.nan,
                }
            )

    special = {
        "w_min_var": w_min_var,
        "w_sharpe": w_sharpe,
    }
    return pd.DataFrame(pareto_rows), special


def main():
    parser = argparse.ArgumentParser(
        description="BL-IV Multi-Objective Portfolio Optimization (sesuai formulasi paper)."
    )
    parser.add_argument("--options-csv", default=str(CSV_DATA_DIR / "ftse100_options.csv"))
    parser.add_argument("--constituents-csv", default=str(CSV_DATA_DIR / "ftse100_constituents.csv"))
    parser.add_argument("--r-f", type=float, default=0.04, help="Risk-free rate tahunan (default 0.04).")
    parser.add_argument("--delta", type=float, default=2.5, help="Market risk aversion delta (default 2.5).")
    parser.add_argument("--tau", type=float, default=0.05, help="BL prior uncertainty tau (default 0.05).")
    parser.add_argument("--period", default="1y", help="Periode historis korelasi rho (default 1y).")
    args = parser.parse_args()

    # Langkah 1: Hitung sigma_IV dari Eq. (3)-(4)
    assets_df = compute_iv_vector(
        options_csv=args.options_csv,
        constituents_csv=args.constituents_csv,
        r_f=args.r_f,
    )
    query_tickers = assets_df["queryTicker"].tolist()
    sigma_iv = assets_df["sigma_IV"].to_numpy(dtype=float)
    w_mkt = assets_df["w_mkt"].to_numpy(dtype=float)

    # Langkah 2: Bangun Sigma_IV = D_IV @ rho @ D_IV (Eq. 5-7)
    _, Sigma_iv = build_iv_covariance(query_tickers, sigma_iv, period=args.period)

    # Langkah 3: Black-Litterman Equilibrium & Posterior (Eq. 8-11)
    # Contoh 2 investor views (dapat disesuaikan dengan eksperimen paper):
    # View 1: Saham pertama (AZN) memiliki expected return tahunan 12%
    # View 2: Saham ke-3 (BP) mengungguli saham ke-19 (VOD) sebesar 4%
    n_assets = len(query_tickers)
    P = np.zeros((2, n_assets))
    P[0, 0] = 1.0
    P[1, 2] = 1.0
    P[1, -2] = -1.0
    Q = np.array([0.12, 0.04])

    pi_iv, mu_bl_iv, _ = black_litterman_iv(
        Sigma_iv, w_mkt, delta=args.delta, tau=args.tau, P=P, Q=Q
    )

    # Langkah 4: Selesaikan MOOP Eq. (12)
    pareto_df, special = solve_moop_pareto(mu_bl_iv, Sigma_iv, r_f=args.r_f)

    assets_df["sigma_IV_pct"] = (assets_df["sigma_IV"] * 100).round(2)
    assets_df["w_mkt_pct"] = (assets_df["w_mkt"] * 100).round(2)
    assets_df["pi_IV_pct"] = (pi_iv * 100).round(2)
    assets_df["mu_BL_IV_pct"] = (mu_bl_iv * 100).round(2)
    assets_df["w_minVar_pct"] = (special["w_min_var"] * 100).round(2)
    assets_df["w_maxSharpe_pct"] = (special["w_sharpe"] * 100).round(2)

    CSV_DATA_DIR.mkdir(parents=True, exist_ok=True)
    assets_out = CSV_DATA_DIR / "ftse100_bl_iv_assets.csv"
    pareto_out = CSV_DATA_DIR / "ftse100_slsqp_pareto_front.csv"
    assets_df.to_csv(assets_out, index=False)
    pareto_df.to_csv(pareto_out, index=False)

    cols = [
        "lseTicker",
        "queryTicker",
        "S",
        "K",
        "C_obs",
        "C_BS",
        "sigma_IV_pct",
        "w_mkt_pct",
        "pi_IV_pct",
        "mu_BL_IV_pct",
        "w_minVar_pct",
        "w_maxSharpe_pct",
    ]
    print("=== PARAMETER ASET & HASIL OPTIMASI BL-IV MOOP ===\n")
    print(assets_df[cols].to_string(index=False))

    print("\n=== CONTOH PARETO FRONT (Eq. 12) ===\n")
    print(pareto_df.head(10).to_string(index=False))
    print(f"\nOutput disimpan ke: {assets_out} & {pareto_out}")


if __name__ == "__main__":
    main()
