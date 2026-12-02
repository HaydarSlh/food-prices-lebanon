"""The data tests (Week 5). Each test only FINDS problems: it returns the failing rows
(an empty table means the test passed). What to do about them, stop the run or
quarantine the rows, is decided by the runner (runner.py), from the test's severity.

T1 to T3 run on the staged tables (pandas); T4 and T5 run on the warehouse tables (SQL, section 7).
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


# --- T4 and T5: on the warehouse tables, in SQL (Week 6) ------------------------------------
# `con` is a DuckDB connection; the table names point at the NEW tables, checked before publish.

def t4_fact_key_unique(con, fact: str = "fact_price") -> pd.DataFrame:
    """T4: (market, commodity, month) is unique in fact_price: the grain of the fact table.
    Returns each key that appears more than once, with how many rows it has."""
    return con.execute(f"""
        SELECT market_key, commodity_key, date_key, count(*) AS n_rows
        FROM {fact}
        GROUP BY market_key, commodity_key, date_key
        HAVING count(*) > 1
    """).df()


def t5_fact_keys_in_dims(con, fact: str = "fact_price", dim_market: str = "dim_market",
                         dim_commodity: str = "dim_commodity", dim_date: str = "dim_date") -> pd.DataFrame:
    """T5: every key in fact_price exists in its dimension (no orphan rows; a NULL key fails too).
    Three anti-joins, one per dimension; returns the failing fact keys with a reason."""
    return con.execute(f"""
        SELECT f.date_key, f.market_key, f.commodity_key, 'market_key not in dim_market' AS reason
        FROM {fact} f LEFT JOIN {dim_market} d ON f.market_key = d.market_key
        WHERE d.market_key IS NULL
        UNION ALL
        SELECT f.date_key, f.market_key, f.commodity_key, 'commodity_key not in dim_commodity'
        FROM {fact} f LEFT JOIN {dim_commodity} d ON f.commodity_key = d.commodity_key
        WHERE d.commodity_key IS NULL
        UNION ALL
        SELECT f.date_key, f.market_key, f.commodity_key, 'date_key not in dim_date'
        FROM {fact} f LEFT JOIN {dim_date} d ON f.date_key = d.date_key
        WHERE d.date_key IS NULL
    """).df()
