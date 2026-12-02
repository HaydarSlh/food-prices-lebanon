"""The star schema (Week 6): build each warehouse table as a DataFrame, ready to publish.

Grain of the fact table: one retail price per market, commodity and month.

  fact_price       (date_key, market_key, commodity_key) + measures
  dim_date         date_key = YYYYMM, with the month's national context (CPI, exchange rate)
  dim_market       market_key, one row per WFP market
  dim_commodity    commodity_key, one row per WFP food commodity
  mart_food_index  (scope, month): the chained "All food" index (decision D13)
  mart_commodity_price  (commodity, month): median dollar prices over markets (BR5, chart 3)

Surrogate keys are deterministic: 1, 2, 3, ... in the order of WFP's numeric ids, so the same
data always gives the same keys. Nothing here reads the clock: run_date is an argument.
"""
import logging

import pandas as pd

from src import config

log = logging.getLogger(__name__)

# The columns of every warehouse table, in order: the schema, written once. The builders below
# select exactly these columns, and publish() refuses a table whose columns differ.
TABLE_COLUMNS = {
    "dim_date": ["date_key", "month_start", "year", "quarter", "month_name", "cpi", "cpi_index",
                 "food_cpi_index", "fx_lbp_per_usd", "fx_index", "official_rate"],
    "dim_market": ["market_key", "market_id", "market_name", "district", "governorate",
                   "latitude", "longitude"],
    "dim_commodity": ["commodity_key", "commodity_id", "commodity_name", "category", "unit_raw",
                      "std_unit", "qty_in_std_unit"],
    "fact_price": ["date_key", "market_key", "commodity_key", "price_lbp", "price_per_unit_lbp",
                   "real_price_lbp", "fx_lbp_per_usd", "usd_market", "usd_official",
                   "usd_official_per_unit", "is_outlier", "run_date"],
    "mart_food_index": ["scope", "month", "food_index", "n_pairs", "n_commodities"],
    "mart_commodity_price": ["commodity", "month", "median_usd_market",
                             "median_usd_official_per_unit", "n_markets"],
}


def add_surrogate_key(dim: pd.DataFrame, natural_id: str, key: str) -> pd.DataFrame:
    """Sort by the WFP id as a number ("9" before "10") and number the rows 1, 2, 3, ..."""
    if dim[natural_id].duplicated().any():
        raise ValueError(f"{natural_id}: an id has two different descriptions; the dimension needs one row per id")
    dim = dim.sort_values(natural_id, key=lambda ids: ids.astype(int)).reset_index(drop=True)
    dim.insert(0, key, range(1, len(dim) + 1))
    return dim


def date_key(months: pd.Series) -> pd.Series:
    """2019-01-01 -> 201901 (an integer key that is also readable)."""
    return months.dt.year * 100 + months.dt.month


def build_dim_market(prices: pd.DataFrame) -> pd.DataFrame:
    cols = ["market_id", "market_name", "district", "governorate", "latitude", "longitude"]
    dim = add_surrogate_key(prices[cols].drop_duplicates(), "market_id", "market_key")
    dim = dim[TABLE_COLUMNS["dim_market"]]
    log.info("star dim_market | %d markets", len(dim))
    return dim


def build_dim_commodity(prices: pd.DataFrame) -> pd.DataFrame:
    cols = ["commodity_id", "commodity", "category", "unit_raw", "std_unit", "qty_in_std_unit"]
    dim = prices[cols].drop_duplicates().rename(columns={"commodity": "commodity_name"})
    dim = add_surrogate_key(dim, "commodity_id", "commodity_key")
    dim = dim[TABLE_COLUMNS["dim_commodity"]]
    log.info("star dim_commodity | %d commodities", len(dim))
    return dim


def build_dim_date(cpi_indices: pd.DataFrame, fx_index: pd.DataFrame, wb: pd.DataFrame,
                   last_month: pd.Timestamp) -> pd.DataFrame:
    """One row per month from config.MIN_MONTH to last_month (decision D8: keep all months from 2012),
    with the national context of the month (decision D6):
      cpi, cpi_index, food_cpi_index   from BR4 (IMF)
      fx_lbp_per_usd, fx_index         from BR4 (RTP national market rate)
      official_rate                    World Bank, yearly: each month takes its year's value
    """
    months = pd.date_range(f"{config.MIN_MONTH}-01", last_month, freq="MS")
    dim = pd.DataFrame({"month": months})
    dim.insert(0, "date_key", date_key(dim["month"]))
    dim["year"] = dim["month"].dt.year
    dim["quarter"] = dim["month"].dt.quarter
    dim["month_name"] = dim["month"].dt.month_name()

    dim = dim.merge(cpi_indices, on="month", how="left", validate="one_to_one")
    dim = dim.merge(fx_index, on="month", how="left", validate="one_to_one")
    official = (wb.loc[wb["indicator"] == "official_rate_lbp_per_usd", ["year", "value"]]
                  .rename(columns={"value": "official_rate"}))
    official["year"] = official["year"].astype(int)
    dim = dim.merge(official, on="year", how="left", validate="many_to_one")

    dim["month_start"] = dim.pop("month").dt.date   # stored as a DATE
    dim = dim[TABLE_COLUMNS["dim_date"]]
    nulls = {c: int(n) for c, n in dim.isna().sum().items() if n}
    log.info("star dim_date | %d months %s to %s | NULL values per column: %s",
             len(dim), dim["month_start"].iloc[0], dim["month_start"].iloc[-1], nulls or "none")
    return dim


def build_fact_price(priced: pd.DataFrame, dim_market: pd.DataFrame, dim_commodity: pd.DataFrame,
                     run_date: str) -> pd.DataFrame:
    """One row per price, with the three keys and the measures from BR1 to BR3.

    Left joins: a price whose market or commodity is missing from its dimension keeps a NULL
    key, and data test T5 stops the run on it (nothing is dropped quietly).
    """
    fact = priced.merge(dim_market[["market_id", "market_key"]], on="market_id",
                        how="left", validate="many_to_one")
    fact = fact.merge(dim_commodity[["commodity_id", "commodity_key"]], on="commodity_id",
                      how="left", validate="many_to_one")
    assert len(fact) == len(priced), "a key lookup changed the row count"
    fact["date_key"] = date_key(fact["month"])
    fact["run_date"] = pd.Timestamp(run_date).date()
    fact = fact[TABLE_COLUMNS["fact_price"]]
    log.info("star fact_price | %s rows", f"{len(fact):,}")
    return fact.sort_values(["date_key", "market_key", "commodity_key"]).reset_index(drop=True)


def build_mart_food_index(food_index: pd.DataFrame) -> pd.DataFrame:
    """mart_food_index from BR4 (rules.br4_food_index_mart), with month stored as a DATE."""
    mart = food_index.copy()
    mart["month"] = mart["month"].dt.date
    log.info("star mart_food_index | %d scopes x %d months", mart["scope"].nunique(), mart["month"].nunique())
    return mart[TABLE_COLUMNS["mart_food_index"]]


def build_mart_commodity_price(commodity_price: pd.DataFrame) -> pd.DataFrame:
    """mart_commodity_price from BR5 (rules.br5_commodity_price), with month stored as a DATE."""
    mart = commodity_price.copy()
    mart["month"] = mart["month"].dt.date
    log.info("star mart_commodity_price | %d commodities x %d months", mart["commodity"].nunique(),
             mart["month"].nunique())
    return mart[TABLE_COLUMNS["mart_commodity_price"]]
