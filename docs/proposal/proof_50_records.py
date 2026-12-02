"""Proposal proof: pull real records from each source with code and print at least 50 of each.

Run from the project folder:
    pip install -r requirements.txt
    python proof_50_records.py
Take a screenshot of the output (or save it: python proof_50_records.py > proof_output.txt).
"""
import pandas as pd

from src.extract import wfp_prices, worldbank

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)
pd.set_option("display.max_rows", 200)


def show(title: str, df: pd.DataFrame, cols: list[str]) -> None:
    print("=" * 100)
    print(f"{title}: {len(df):,} records pulled")
    print("=" * 100)
    print(df[cols].head(50).to_string(index=True))
    print()


if __name__ == "__main__":
    wfp = wfp_prices.extract()
    show(
        "SOURCE 1 - WFP food prices, Lebanon (HDX)",
        wfp,
        ["date", "admin1", "market", "commodity", "unit", "currency", "price", "usdprice"],
    )
    print(f"Date range: {wfp['date'].min()} to {wfp['date'].max()}; "
          f"{wfp['market'].nunique()} markets, {wfp['commodity'].nunique()} commodities\n")

    wb = worldbank.extract()
    show("SOURCE 2 - World Bank Indicators API, Lebanon", wb, ["country", "indicator", "year", "value"])

    assert len(wfp) >= 50 and len(wb) >= 50, "Fewer than 50 records from a source"
    print("OK: both sources returned at least 50 real records. Raw files and manifest in data/raw/")
