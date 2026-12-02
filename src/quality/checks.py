"""The data tests (Week 5). Each test only FINDS problems: it returns the failing rows
(an empty table means the test passed). What to do about them, stop the run or
quarantine the rows, is decided by the runner (runner.py), from the test's severity.

T1 to T3 run on the staged tables; T4 and T5 run on the warehouse tables (section 7).
"""
import pandas as pd

from src import config


def t1_record_count(staged) -> pd.DataFrame:
    """T1: we parsed as many rows as the source file holds, and not zero.

    `staged` is a staging.Staged: rows_in_file was counted independently of pandas
    (csv module, or the API's own "total"), rows_parsed is what we read.
    """
    if staged.rows_parsed == staged.rows_in_file and staged.rows_parsed > 0:
        return pd.DataFrame()  # passed
    return pd.DataFrame([{"source": staged.source, "rows_in_file": staged.rows_in_file,
                          "rows_parsed": staged.rows_parsed}])


def t2_usable_price(prices: pd.DataFrame, run_date: str) -> pd.DataFrame:
    """T2: a usable price row has a price > 0, a unit known in config/units.csv, and a
    month between config.MIN_MONTH and the run month. Returns the failing rows with a
    `reason` column naming every rule they break.
    """
    run_month = pd.Timestamp(run_date).to_period("M").to_timestamp()  # 2026-12-01 -> 2026-12-01
    min_month = pd.Timestamp(f"{config.MIN_MONTH}-01")

    reasons = pd.Series("", index=prices.index)

    def add(rule_broken: pd.Series, text: str) -> None:
        reasons[rule_broken] = reasons[rule_broken] + text + "; "

    add(prices["price_lbp"].isna(), "price missing")
    add(prices["price_lbp"] <= 0, "price not > 0")              # NaN <= 0 is False: counted once
    add(prices["qty_in_std_unit"].isna(), "unit not in config/units.csv")
    add(prices["month"].isna(), "month missing")
    add(prices["month"] < min_month, f"month before {config.MIN_MONTH}")
    add(prices["month"] > run_month, "month after the run month")

    failing = prices[reasons != ""].copy()
    failing["reason"] = reasons[reasons != ""].str.rstrip("; ")
    return failing


def t3_one_std_unit(prices: pd.DataFrame) -> pd.DataFrame:
    """T3: each commodity has exactly one standard unit, so its prices per unit can be
    compared month to month (BR1). Returns the commodities that have more than one.
    """
    n_units = prices.groupby("commodity")["std_unit"].nunique(dropna=False)
    return n_units[n_units != 1].rename("n_std_units").reset_index()
