"""Joins (Week 6, Lab 3): bring the exchange rate and the CPI next to each price.

Every join here follows the same four rules:
  1. LEFT join: every price row is kept, matched or not;
  2. validate="many_to_one": many prices may share one rate or CPI value, but the right-hand
     table must have at most one row per key, otherwise pandas raises (no silent duplication);
  3. the row count after the join equals the row count before (asserted);
  4. the anti-join (price rows that found nothing) is reported in the log with a reason,
     and returned as a small table. The rows themselves are never dropped.

  J1  prices -> market exchange rate (RTP) on (market_name, month)
  J2  prices -> monthly CPI (IMF) on month
"""
import logging

import pandas as pd

from src import config

log = logging.getLogger(__name__)

NO_ROW = "no row for this key in the source"
NULL_VALUE = "the source row has no value"


def left_join_checked(left: pd.DataFrame, right: pd.DataFrame, on: list[str], value_col: str,
                      join_name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Left-join `right` onto `left` and report what did not match.

    Returns (joined table, anti-join report). The report has one line per unmatched key:
    join, the key columns, reason, rows.
    """
    n_before = len(left)
    joined = left.merge(right[on + [value_col]], on=on, how="left",
                        validate="many_to_one", indicator=True)
    assert len(joined) == n_before, f"{join_name} changed the row count"

    # why a row has no value: no matching key at all, or a key whose value is NULL
    reason = pd.Series(pd.NA, index=joined.index, dtype="object")
    reason[joined["_merge"] == "left_only"] = NO_ROW
    reason[(joined["_merge"] == "both") & joined[value_col].isna()] = NULL_VALUE
    joined = joined.drop(columns="_merge")

    unmatched = joined[reason.notna()].assign(reason=reason[reason.notna()])
    report = unmatched.groupby(on + ["reason"]).size().rename("rows").reset_index()
    report.insert(0, "join", join_name)

    log.info("join %s on %s | rows in %s | rows out %s | matched %s | unmatched %s",
             join_name, on, f"{n_before:,}", f"{len(joined):,}",
             f"{n_before - len(unmatched):,}", f"{len(unmatched):,}")
    for line in report.head(config.MAX_UNMATCHED_LOGGED).itertuples(index=False):
        log.warning("join %s unmatched: %s", join_name, line._asdict())
    if len(report) > config.MAX_UNMATCHED_LOGGED:
        log.warning("join %s: ... and %d more unmatched keys", join_name,
                    len(report) - config.MAX_UNMATCHED_LOGGED)
    return joined, report


def monthly_cpi(imf_cpi: pd.DataFrame, series: str = config.DEFLATOR_SERIES) -> pd.DataFrame:
    """The right-hand table of J2: one row per month, column `cpi`, from the staged IMF table."""
    cpi = imf_cpi.loc[imf_cpi["series"] == series, ["month", "value"]].rename(columns={"value": "cpi"})
    if cpi.empty:
        raise ValueError(f"no IMF series named {series!r}")
    return cpi.reset_index(drop=True)


def j1_market_fx(prices: pd.DataFrame, market_fx: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """J1: add fx_lbp_per_usd, the market rate of the price's own market and month."""
    return left_join_checked(prices, market_fx, ["market_name", "month"], "fx_lbp_per_usd", "J1 market fx")


def j2_cpi(prices: pd.DataFrame, cpi: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """J2: add cpi, the all-items CPI of the price's month (same for every market)."""
    return left_join_checked(prices, cpi, ["month"], "cpi", "J2 cpi")
