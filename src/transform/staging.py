"""Staging: each source cleaned on its own, at its own grain. No joins between sources here.

Week 5's six cleaning steps, always in this order:
  1. rename      the source's column names to ours
  2. cast        text to dates and numbers (an unreadable value becomes NULL, never a guess)
  3. standardize strip spaces; look up the WFP unit in config/units.csv
  4. placeholders -> NULL   empty strings become real missing values
  5. one row per key        exact duplicate copies are removed and counted
  6. flag        mark suspicious rows (is_outlier) but keep them

Rows that are out of scope are removed by a written rule (config.py) between steps 4 and 5,
and counted. Rows that are unusable are NOT removed here: data test T2 quarantines them,
so every lost row is visible somewhere.
"""
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from src import config
from src.extract.common import count_csv_records
from src.extract.imf_cpi import count_obs_in_text, parse_observations
from src.extract.wfp_prices import parse_csv
from src.extract.worldbank import parse_page

log = logging.getLogger(__name__)


@dataclass
class Staged:
    """What a staging function hands on: the clean table plus the counts the tests need."""

    source: str
    table: pd.DataFrame
    rows_in_file: int            # records the source itself holds (data test T1)
    rows_parsed: int             # rows we actually read (data test T1)
    rows_out_of_scope: int = 0   # removed by a written scope rule
    rows_duplicate: int = 0      # exact copies removed in step 5
    side: dict = field(default_factory=dict)  # small side tables, e.g. WFP's own exchange rate


def log_step(source: str, step: str, rows_in: int, rows_out: int) -> None:
    """Every step logs its row count in and out (project rule, Week 7)."""
    log.info("stage %s | %-22s | rows in %7s | rows out %7s", source, step, f"{rows_in:,}", f"{rows_out:,}")


def blank_to_null(df: pd.DataFrame) -> pd.DataFrame:
    """Step 4: empty text cells become real missing values (pd.NA)."""
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].replace("", pd.NA)
    return df


def strip_text(df: pd.DataFrame) -> pd.DataFrame:
    """Step 3, first half: remove spaces around every text value ("Akkar " -> "Akkar")."""
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip()
    return df


# --- WFP food prices -------------------------------------------------------------------

def load_units(path: Path = config.UNITS_FILE) -> pd.DataFrame:
    """The unit mapping kept in config/units.csv: unit_raw -> qty_in_std_unit, std_unit."""
    units = pd.read_csv(path, dtype={"unit_raw": str, "qty_in_std_unit": float, "std_unit": str})
    if units["unit_raw"].duplicated().any():
        raise ValueError(f"{path}: a raw unit is listed twice")
    return units


def attach_units(df: pd.DataFrame, units: pd.DataFrame) -> pd.DataFrame:
    """Step 3, second half: add qty_in_std_unit and std_unit for each raw unit.

    A left join on the mapping file, so no price row is ever lost; a unit missing from
    the file gets NULLs here and is quarantined by data test T2.
    "many_to_one" makes pandas raise if the mapping had two lines for one unit.
    """
    out = df.merge(units, on="unit_raw", how="left", validate="many_to_one")
    assert len(out) == len(df), "unit lookup changed the row count"
    return out


def flag_outliers(df: pd.DataFrame, ratio: float = config.OUTLIER_RATIO) -> pd.DataFrame:
    """Step 6: is_outlier = the price is more than `ratio` times, or less than 1/ratio of,
    the same commodity's price in the same market in its previous priced month.
    Flagged rows are kept; the flag is only for the log and the dashboard.
    """
    df = df.sort_values(["market_id", "commodity_id", "month"]).copy()
    previous = df.groupby(["market_id", "commodity_id"])["price_lbp"].shift(1)
    change = df["price_lbp"] / previous
    df["is_outlier"] = ((change > ratio) | (change < 1 / ratio)).fillna(False)
    return df.reset_index(drop=True)


def stg_wfp_prices(path: Path, units: pd.DataFrame) -> Staged:
    """WFP retail prices -> one row per (market, commodity, month), food only."""
    source = "wfp"
    content = Path(path).read_bytes()
    rows_in_file = count_csv_records(content)  # counted by the csv module, for T1
    raw = parse_csv(content)                    # every value read as text
    df = raw.copy()
    n_parsed = len(df)

    # 1. rename
    df = df.rename(columns={
        "admin1": "governorate", "admin2": "district", "market": "market_name",
        "price": "price_lbp", "usdprice": "usd_official", "unit": "unit_raw",
    })
    log_step(source, "1 rename", n_parsed, len(df))

    # 2. cast: the date has one known format; prices and coordinates are numbers
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()  # 2019-01-15 -> 2019-01-01
    for col in ["price_lbp", "usd_official", "latitude", "longitude"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # market_id and commodity_id stay text: they are labels, not quantities
    log_step(source, "2 cast", n_parsed, len(df))

    # 3. standardize
    df = strip_text(df)
    df = attach_units(df, units)
    log_step(source, "3 standardize", n_parsed, len(df))

    # 4. placeholders -> NULL
    df = blank_to_null(df)
    log_step(source, "4 placeholders->NULL", n_parsed, len(df))

    # scope rule: non-food rows are not food prices. WFP's own exchange rate is kept
    # aside (not in the price table) for the Beirut cross-check against RTP.
    is_non_food = df["category"] == config.WFP_OUT_OF_SCOPE_CATEGORY
    wfp_fx = (df.loc[df["commodity"] == config.WFP_FX_COMMODITY, ["market_name", "month", "price_lbp"]]
                .rename(columns={"price_lbp": "fx_wfp_lbp_per_usd"})
                .reset_index(drop=True))
    rows_out_of_scope = int(is_non_food.sum())
    before = len(df)
    df = df[~is_non_food]
    log_step(source, "scope: drop non-food", before, len(df))

    # 5. one row per key: remove exact copies only. Two different prices for the same
    # (market, commodity, month) are left in, so data test T4 stops the run on them.
    before = len(df)
    df = df.drop_duplicates()
    rows_duplicate = before - len(df)
    log_step(source, "5 drop exact copies", before, len(df))

    # 6. flag
    df = flag_outliers(df)
    log.info("stage %s | %d rows flagged is_outlier (kept)", source, int(df["is_outlier"].sum()))
    log_step(source, "6 flag", len(df), len(df))

    # every parsed row is either still here, out of scope, or a removed copy
    assert n_parsed == len(df) + rows_out_of_scope + rows_duplicate, "WFP staging lost rows"
    return Staged(source, df, rows_in_file, n_parsed, rows_out_of_scope, rows_duplicate,
                  side={"wfp_fx": wfp_fx})


# --- World Bank Real Time Prices: market exchange rate ------------------------------------

def stg_market_fx(path: Path) -> Staged:
    """RTP file -> one row per (market_name, month) with the closing unofficial rate."""
    source = "rtp_fx"
    content = Path(path).read_bytes()
    rows_in_file = count_csv_records(content)
    raw = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    n_parsed = len(raw)

    # 1. rename (and keep only the three columns we use; the rest are empty for Lebanon)
    df = raw[["mkt_name", "DATES", "c_exchange_rate_unofficial"]].rename(columns={
        "mkt_name": "market_name", "DATES": "month", "c_exchange_rate_unofficial": "fx_lbp_per_usd",
    })
    log_step(source, "1 rename", n_parsed, len(df))

    # 2. cast: dates are already the first of the month
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m-%d", errors="coerce")
    df["fx_lbp_per_usd"] = pd.to_numeric(df["fx_lbp_per_usd"], errors="coerce")
    log_step(source, "2 cast", n_parsed, len(df))

    # 3. standardize, 4. placeholders -> NULL
    df = blank_to_null(strip_text(df))
    log_step(source, "3-4 strip, NULLs", n_parsed, len(df))
    n_no_rate = int(df["fx_lbp_per_usd"].isna().sum())
    if n_no_rate:
        log.warning("stage %s | %d rows have no rate (kept as NULL; the join reports them)", source, n_no_rate)

    # scope rule: "Market Average" is not one of WFP's markets
    is_average = df["market_name"] == config.RTP_OUT_OF_SCOPE_MARKET
    rows_out_of_scope = int(is_average.sum())
    before = len(df)
    df = df[~is_average]
    log_step(source, "scope: drop average", before, len(df))

    # 5. one row per key (exact copies). A conflicting copy would make join J1 raise,
    # because that join is checked with validate="many_to_one".
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    rows_duplicate = before - len(df)
    log_step(source, "5 drop exact copies", before, len(df))

    assert n_parsed == len(df) + rows_out_of_scope + rows_duplicate, "RTP staging lost rows"
    return Staged(source, df, rows_in_file, n_parsed, rows_out_of_scope, rows_duplicate)


# --- World Bank Indicators API ---------------------------------------------------------

def stg_wb_indicators(paths: list[Path]) -> Staged:
    """The saved API pages -> long table (indicator, year, value). NULL values are kept."""
    source = "worldbank"
    records = []
    totals = {}  # indicator -> how many records the API says it has (for T1)
    for path in paths:
        content = Path(path).read_bytes()
        _, page_records = parse_page(content)  # raises if the page is an API error
        records += page_records
        indicator_id = Path(path).name.split("_p")[0]  # "FP.CPI.TOTL_p1.json" -> "FP.CPI.TOTL"
        totals[indicator_id] = int(json.loads(content)[0]["total"])  # same number on every page
    rows_in_file = sum(totals.values())
    n_parsed = len(records)

    # 1. rename: pick the three fields we need out of each nested record
    df = pd.DataFrame({
        "indicator_id": [r["indicator"]["id"] for r in records],
        "year": [r["date"] for r in records],
        "value": [r["value"] for r in records],
    })
    df["indicator"] = df["indicator_id"].map(config.WB_INDICATORS)  # readable name from config
    log_step(source, "1 rename", n_parsed, len(df))

    # 2. cast
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    log_step(source, "2 cast", n_parsed, len(df))

    # 3-4. nothing to strip; the API already sends null for a missing value. Kept and logged.
    for indicator, n_null in df[df["value"].isna()].groupby("indicator").size().items():
        log.info("stage %s | %s: %d years with no value (kept as NULL)", source, indicator, n_null)

    # 5. one row per (indicator, year)
    before = len(df)
    df = df.drop_duplicates().sort_values(["indicator", "year"]).reset_index(drop=True)
    rows_duplicate = before - len(df)
    log_step(source, "5 drop exact copies", before, len(df))

    assert n_parsed == len(df) + rows_duplicate, "World Bank staging lost rows"
    return Staged(source, df, rows_in_file, n_parsed, rows_duplicate=rows_duplicate)


# --- IMF monthly CPI ---------------------------------------------------------------------

def stg_imf_cpi(paths: list[Path]) -> Staged:
    """The saved IMF answers (one XML file per series) -> long table (month, series, value).

    series is "cpi_all" or "cpi_food" (names from config.IMF_SERIES); one row per (month, series).
    """
    source = "imf_cpi"
    frames = []
    rows_in_file = 0  # observations counted on the raw text, for T1
    for path in paths:
        content = Path(path).read_bytes()
        key = Path(path).stem                      # "LBN.CPI._T.IX.M.xml" -> "LBN.CPI._T.IX.M"
        if key not in config.IMF_SERIES:
            raise ValueError(f"{path}: not one of the IMF series in config.IMF_SERIES")
        rows_in_file += count_obs_in_text(content)
        obs = pd.DataFrame(parse_observations(content), dtype=str)  # every value read as text
        obs["series"] = config.IMF_SERIES[key]
        frames.append(obs)
    raw = pd.concat(frames, ignore_index=True)
    n_parsed = len(raw)

    # 1. rename (and keep the three columns we use)
    df = raw.rename(columns={"TIME_PERIOD": "month", "OBS_VALUE": "value"})[["month", "series", "value"]]
    log_step(source, "1 rename", n_parsed, len(df))

    # 2. cast: SDMX writes a month as "2019-M01" -> 2019-01-01
    df["month"] = pd.to_datetime(df["month"], format="%Y-M%m", errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    log_step(source, "2 cast", n_parsed, len(df))

    # 3. standardize, 4. placeholders -> NULL (an unreadable month or value is now NULL)
    df = blank_to_null(strip_text(df))
    n_null = int(df["month"].isna().sum() + df["value"].isna().sum())
    if n_null:
        log.warning("stage %s | %d NULL months or values (kept; the join reports them)", source, n_null)
    log_step(source, "3-4 strip, NULLs", n_parsed, len(df))

    # 5. one row per (month, series)
    before = len(df)
    df = df.drop_duplicates().sort_values(["series", "month"]).reset_index(drop=True)
    rows_duplicate = before - len(df)
    log_step(source, "5 drop exact copies", before, len(df))

    assert n_parsed == len(df) + rows_duplicate, "IMF staging lost rows"
    return Staged(source, df, rows_in_file, n_parsed, rows_duplicate=rows_duplicate)
