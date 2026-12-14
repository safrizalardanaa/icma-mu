import argparse
from io import StringIO
import os
from pathlib import Path
import time
import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_DATA_DIR = PROJECT_ROOT / "CSV" / "data"


# Mapping konstituen FTSE 100 (.L) ke ticker ADR yang diperdagangkan di bursa US (NYSE/NASDAQ)
FTSE100_TO_US_ADR: dict[str, str] = {
    "AZN.L": "AZN",    # AstraZeneca
    "BP.L": "BP",      # BP plc
    "SHEL.L": "SHEL",  # Shell plc
    "HSBA.L": "HSBC",  # HSBC Holdings
    "GSK.L": "GSK",    # GSK plc
    "RIO.L": "RIO",    # Rio Tinto
    "ULVR.L": "UL",    # Unilever
    "VOD.L": "VOD",    # Vodafone Group
    "BARC.L": "BCS",   # Barclays
    "LLOY.L": "LYG",   # Lloyds Banking Group
    "NWG.L": "NWG",    # NatWest Group
    "BATS.L": "BTI",   # British American Tobacco
    "DGE.L": "DEO",    # Diageo
    "REL.L": "RELX",   # RELX
    "PRU.L": "PUK",    # Prudential
    "HLN.L": "HLN",    # Haleon
    "IHG.L": "IHG",    # InterContinental Hotels Group
    "SN.L": "SNN",     # Smith & Nephew
    "NG.L": "NGG",     # National Grid
    "RTO.L": "RTO",    # Rentokil Initial
    "CCEP.L": "CCEP",  # Coca-Cola Europacific Partners
    "PSH.L": "PSHZF",  # Pershing Square Holdings (OTC)
    "WPP.L": "WPP",    # WPP plc
    "PSON.L": "PSO",   # Pearson
    "BT-A.L": "BTGOF", # BT Group (OTC)
}


def get_ftse100_constituents(
    constituents_csv: str = str(CSV_DATA_DIR / "ftse100_constituents.csv"),
    refresh: bool = False,
) -> pd.DataFrame:
    """Mengambil tabel konstituen FTSE 100 dari CSV lokal (jika ada) atau Wikipedia."""
    if not refresh and os.path.exists(constituents_csv):
        df = pd.read_csv(constituents_csv)
        if "YahooTicker" in df.columns:
            return df

    url = "https://en.wikipedia.org/wiki/FTSE_100_Index"
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()

    tables = pd.read_html(StringIO(resp.text))
    ftse_table = next(t for t in tables if "Ticker" in t.columns)

    df = ftse_table.copy()
    tickers = []
    for raw in df["Ticker"].astype(str):
        clean = raw.strip().replace(".", "-")
        if not clean.endswith(".L"):
            clean += ".L"
        tickers.append(clean)

    df["YahooTicker"] = tickers
    df["US_ADR"] = df["YahooTicker"].map(FTSE100_TO_US_ADR).fillna("")
    df.to_csv(constituents_csv, index=False)
    return df


def download_ftse_options(
    ticker_pairs: list[tuple[str, str]],
    options_csv: str = str(CSV_DATA_DIR / "ftse100_options.csv"),
    summary_csv: str = str(CSV_DATA_DIR / "ftse100_iv_summary.csv"),
    min_oi: int = 1,
):
    """Mengambil option chain via yfinance dan mengeprint ringkasan Implied Volatility per saham."""
    import yfinance as yf

    all_options = []
    iv_summary_rows = []

    for lse_symbol, query_symbol in ticker_pairs:
        try:
            tk = yf.Ticker(query_symbol)
            expirations = tk.options

            if not expirations:
                print(f"[-] {lse_symbol} ({query_symbol}): tidak ada data opsi di Yahoo Finance")
                continue

            stock_options = []
            for exp in expirations:
                chain = tk.option_chain(exp)

                calls = chain.calls.copy()
                calls["optionType"] = "CALL"
                calls["expirationDate"] = exp
                calls["lseTicker"] = lse_symbol
                calls["queryTicker"] = query_symbol

                puts = chain.puts.copy()
                puts["optionType"] = "PUT"
                puts["expirationDate"] = exp
                puts["lseTicker"] = lse_symbol
                puts["queryTicker"] = query_symbol

                stock_options.extend([calls, puts])

            df_stock = pd.concat(stock_options, ignore_index=True)
            all_options.append(df_stock)

            if "impliedVolatility" in df_stock.columns and "openInterest" in df_stock.columns:
                valid_iv = df_stock.dropna(subset=["impliedVolatility", "openInterest"])
                valid_iv = valid_iv[
                    (valid_iv["impliedVolatility"] > 0) & (valid_iv["openInterest"] >= min_oi)
                ]
                if valid_iv.empty:
                    print(
                        f"[-] {lse_symbol} -> {query_symbol}: {len(expirations)} expiry, "
                        f"tidak ada kontrak dengan IV > 0 dan OI >= {min_oi}"
                    )
                else:
                    grouped = valid_iv.groupby("optionType")["impliedVolatility"].agg(
                        count="count",
                        mean_iv_pct=lambda s: s.mean() * 100,
                        median_iv_pct=lambda s: s.median() * 100,
                        min_iv_pct=lambda s: s.min() * 100,
                        max_iv_pct=lambda s: s.max() * 100,
                    )
                    print(
                        f"[+] {lse_symbol} -> {query_symbol} "
                        f"({len(expirations)} expiry, {len(valid_iv)}/{len(df_stock)} kontrak valid):"
                    )
                    for opt_type, row in grouped.iterrows():
                        print(
                            f"    {opt_type:<4} | n={int(row['count']):<4} | "
                            f"Mean={row['mean_iv_pct']:6.2f}% | Median={row['median_iv_pct']:6.2f}% | "
                            f"Min={row['min_iv_pct']:6.2f}% | Max={row['max_iv_pct']:6.2f}%"
                        )
                        iv_summary_rows.append(
                            {
                                "lseTicker": lse_symbol,
                                "queryTicker": query_symbol,
                                "expirationsCount": len(expirations),
                                "optionType": opt_type,
                                "contractsCount": int(row["count"]),
                                "meanIV_pct": round(float(row["mean_iv_pct"]), 4),
                                "medianIV_pct": round(float(row["median_iv_pct"]), 4),
                                "minIV_pct": round(float(row["min_iv_pct"]), 4),
                                "maxIV_pct": round(float(row["max_iv_pct"]), 4),
                            }
                        )

            time.sleep(0.25)
        except Exception as e:
            print(f"[!] Error pada {lse_symbol} ({query_symbol}): {e}")

    if all_options:
        df_all = pd.concat(all_options, ignore_index=True)
        df_all.to_csv(options_csv, index=False)
        print(f"\nSelesai! {len(df_all)} kontrak opsi disimpan ke {options_csv}")

    if iv_summary_rows:
        df_summary = pd.DataFrame(iv_summary_rows)
        df_summary.to_csv(summary_csv, index=False)
        print(f"Ringkasan Implied Volatility disimpan ke {summary_csv}")
    else:
        print("\nTidak ada data opsi / implied volatility yang ditemukan.")


def main():
    parser = argparse.ArgumentParser(
        description="Ambil daftar konstituen FTSE 100 dan download option chain + Implied Volatility via ADR US (yfinance)."
    )
    parser.add_argument(
        "--list-only",
        action="store_true",
        help="Hanya ambil dan tampilkan daftar konstituen FTSE 100 tanpa mendownload option chain.",
    )
    parser.add_argument(
        "--refresh-list",
        action="store_true",
        help="Ambil ulang daftar konstituen FTSE 100 dari Wikipedia.",
    )
    parser.add_argument(
        "--source",
        choices=["adr", "lse"],
        default="adr",
        help="Gunakan 'adr' (ticker ADR US untuk emiten FTSE 100) atau 'lse' (ticker .L langsung).",
    )
    parser.add_argument(
        "--constituents-csv",
        default=str(CSV_DATA_DIR / "ftse100_constituents.csv"),
        help="Nama file CSV daftar konstituen FTSE 100.",
    )
    parser.add_argument(
        "--options-csv",
        default=str(CSV_DATA_DIR / "ftse100_options.csv"),
        help="Nama file CSV output kontrak opsi.",
    )
    parser.add_argument(
        "--summary-csv",
        default=str(CSV_DATA_DIR / "ftse100_iv_summary.csv"),
        help="Nama file CSV output ringkasan Implied Volatility.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Batasi jumlah ticker yang diproses (0 = semua).",
    )
    args = parser.parse_args()

    df_ftse = get_ftse100_constituents(
        constituents_csv=args.constituents_csv,
        refresh=args.refresh_list,
    )
    print(f"Total konstituen FTSE 100: {len(df_ftse)}")

    if args.list_only:
        print(df_ftse.head(10).to_string(index=False))
        return

    if args.source == "adr":
        ticker_pairs = [
            (lse, FTSE100_TO_US_ADR[lse])
            for lse in df_ftse["YahooTicker"].tolist()
            if lse in FTSE100_TO_US_ADR
        ]
        print(f"Memproses {len(ticker_pairs)} emiten FTSE 100 yang memiliki mapping ADR US...\n")
    else:
        ticker_pairs = [(lse, lse) for lse in df_ftse["YahooTicker"].tolist()]
        print(f"Memproses {len(ticker_pairs)} emiten FTSE 100 (.L)...\n")

    if args.limit > 0:
        ticker_pairs = ticker_pairs[: args.limit]

    download_ftse_options(
        ticker_pairs,
        options_csv=args.options_csv,
        summary_csv=args.summary_csv,
    )


if __name__ == "__main__":
    main()
