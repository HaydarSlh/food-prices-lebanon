"""Every read of the warehouse that the dashboard makes (plan section 9).

Each query opens a short read-only DuckDB connection, runs one SELECT and closes it at once,
so the dashboard never keeps the file open while the pipeline wants to write it.

All the numbers come from the pipeline. The only arithmetic here is display arithmetic on
published indices (January 2019 = 100): "index / 100" gives the "×N" multiple, "index - 100"
the % change since January 2019, and the ratio of two months the change in one month.
"""
import time

import duckdb
import pandas as pd

from src import config

START_MONTH = f"{config.BASE_MONTH}-01"     # the dashboard starts at January 2019 (D8)

# the tables the Answer tab needs; without them the dashboard says "run the pipeline first"
ANSWER_TABLES = ["dim_date", "dim_market", "dim_commodity", "mart_food_index", "mart_commodity_price"]


def query(sql: str, params: list | None = None) -> pd.DataFrame:
    """Run one SELECT on a short read-only connection and return the rows as a DataFrame.
    If the pipeline is writing the file at this very moment, wait half a second and try again."""
    for attempt in range(1, 4):
        try:
            con = duckdb.connect(str(config.DB_PATH), read_only=True)
            try:
                return con.execute(sql, params or []).df()
            finally:
                con.close()                      # closed even if the query fails
        except duckdb.IOException:               # "could not set lock on file": the pipeline holds it
            if attempt == 3:
                raise
            time.sleep(0.5)


def has_tables(names: list[str]) -> bool:
    """True if the warehouse file exists and holds every table in `names`."""
    if not config.DB_PATH.exists():
        return False
    found = query("SELECT table_name FROM information_schema.tables")["table_name"].tolist()
    return all(name in found for name in names)


def warehouse_ready() -> bool:
    return has_tables(ANSWER_TABLES)


# ---------------------------------------------------------------- Answer tab

def data_as_of() -> pd.Series:
    """The last successful run date and the latest month that has a food index."""
    last_run = "(SELECT max(run_date) FROM run_log WHERE status = 'success')" if has_tables(["run_log"]) else "NULL"
    return query(f"""
        SELECT {last_run} AS last_run,
               (SELECT max(month) FROM mart_food_index WHERE food_index IS NOT NULL) AS latest_month
    """).iloc[0]


def scopes() -> list[str]:
    """The governorate filter: "National" first, then the 8 governorates in alphabetical order."""
    governorates = query("SELECT DISTINCT governorate FROM dim_market ORDER BY governorate")
    return [config.NATIONAL_SCOPE] + governorates["governorate"].tolist()


def commodities() -> pd.DataFrame:
    """The commodity filter: the 29 food commodities and their standard unit (kg, L, each)."""
    return query("SELECT commodity_name, std_unit FROM dim_commodity ORDER BY commodity_name")


def index_lines(scope: str) -> pd.DataFrame:
    """Chart 1: the food index of one scope, with the CPI and exchange-rate indices, since 2019-01."""
    return query("""
        SELECT m.month, m.food_index, d.cpi_index, d.fx_index
        FROM mart_food_index AS m
        LEFT JOIN dim_date AS d ON d.month_start = m.month
        WHERE m.scope = ? AND m.month >= CAST(? AS DATE)
        ORDER BY m.month
    """, [scope, START_MONTH])


def kpi_rows(scope: str) -> pd.DataFrame:
    """KPI tiles: the latest two months that have a food index, newest first.
    food_multiple is "×N since January 2019"; change_pct is the change since the month before."""
    return query("""
        WITH food AS (
            SELECT month,
                   food_index,
                   LAG(month) OVER (ORDER BY month) AS previous_month,
                   (food_index / LAG(food_index) OVER (ORDER BY month) - 1) * 100 AS change_pct
            FROM mart_food_index
            WHERE scope = ? AND food_index IS NOT NULL
        )
        SELECT f.month, f.previous_month, f.change_pct,
               f.food_index / 100 AS food_multiple,
               d.cpi_index / 100  AS cpi_multiple,
               d.fx_index / 100   AS fx_multiple
        FROM food AS f
        LEFT JOIN dim_date AS d ON d.month_start = f.month
        ORDER BY f.month DESC
        LIMIT 2
    """, [scope])


def governorate_change() -> pd.DataFrame:
    """Chart 2: % change of the food index since January 2019, in the latest month, per scope."""
    return query("""
        SELECT scope, month, food_index - 100 AS pct_change
        FROM mart_food_index
        WHERE month = (SELECT max(month) FROM mart_food_index WHERE food_index IS NOT NULL)
          AND food_index IS NOT NULL
        ORDER BY pct_change
    """)


def commodity_prices(commodity: str) -> pd.DataFrame:
    """Chart 3: the median US$ prices per standard unit of one commodity since 2019-01 (BR5)."""
    return query("""
        SELECT month, median_usd_market, median_usd_official_per_unit, n_markets
        FROM mart_commodity_price
        WHERE commodity = ? AND month >= CAST(? AS DATE)
        ORDER BY month
    """, [commodity, START_MONTH])


def last_price_month(commodity: str):
    """The last month with a price for this commodity, at any date (for the "no data" message)."""
    return query("SELECT max(month) AS month FROM mart_commodity_price WHERE commodity = ?",
                 [commodity])["month"].iloc[0]


# ---------------------------------------------------------------- Pipeline tab

def last_runs(limit: int = 10) -> pd.DataFrame:
    """The latest runs from run_log, newest first."""
    if not has_tables(["run_log"]):
        return pd.DataFrame()
    return query("SELECT * FROM run_log ORDER BY started_at DESC LIMIT ?", [limit])


def test_results(run_date) -> pd.DataFrame:
    """The data-test results (T1 to T5) recorded for one run date."""
    if not has_tables(["dq_test_results"]):
        return pd.DataFrame()
    return query("SELECT test, severity, rows_failed, status FROM dq_test_results WHERE run_date = ?",
                 [run_date])


def quarantine(run_date, limit: int = 200) -> tuple[int, pd.DataFrame]:
    """How many rows were quarantined for one run date, and the first `limit` of them."""
    if not has_tables(["quarantine"]):
        return 0, pd.DataFrame()
    total = query("SELECT count(*) AS n FROM quarantine WHERE run_date = ?", [run_date])["n"].iloc[0]
    rows = query("""
        SELECT market_name, commodity, month, price_lbp, unit_raw, test_name, reason
        FROM quarantine WHERE run_date = ? ORDER BY market_name, commodity, month LIMIT ?
    """, [run_date, limit])
    return int(total), rows
