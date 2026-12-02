"""Business rules (Week 6): the project's own definitions, written once, documented in
docs/business_rules.md. Each rule is one small function that adds one column and logs it.

Parameters such as the base month are arguments: nothing here reads the clock, so the same
input always gives the same output (Week 7).

  BR1  price_per_unit_lbp = price_lbp / qty_in_std_unit
  BR2  usd_market         = price_per_unit_lbp / fx_lbp_per_usd
       usd_official_per_unit = usd_official / qty_in_std_unit
  BR3  real_price_lbp     = price_per_unit_lbp x CPI(base_month) / CPI(month)
  BR4  the indices (chained food index, CPI index, exchange-rate index): written next
"""
import logging

import pandas as pd

from src import config

log = logging.getLogger(__name__)


def log_rule(rule: str, df: pd.DataFrame, new_col: str) -> None:
    """Rows in = rows out for every rule; say how many results are NULL and why that can happen."""
    n_null = int(df[new_col].isna().sum())
    log.info("rule %s | rows %s | %s NULL in %s", rule, f"{len(df):,}", f"{n_null:,}", new_col)


def br1_price_per_unit(prices: pd.DataFrame) -> pd.DataFrame:
    """BR1: the price of one standard unit (1 kg, 1 L or 1 item), so that packs of different
    sizes can be compared. Example (Beirut, August 2026): bread, 800 G for 86,119.85 LBP
    -> 86,119.85 / 0.8 = 107,649.81 LBP per kg.
    """
    df = prices.copy()
    df["price_per_unit_lbp"] = df["price_lbp"] / df["qty_in_std_unit"]
    log_rule("BR1 price per unit", df, "price_per_unit_lbp")
    return df


def br2_usd_market(prices: pd.DataFrame) -> pd.DataFrame:
    """BR2: dollar prices per standard unit, at the market rate and at the official rate.

    usd_market            = price_per_unit_lbp / fx_lbp_per_usd   (market rate of that market
                            and month, from J1; NULL when J1 found no rate)
    usd_official_per_unit = usd_official / qty_in_std_unit        (WFP's own dollar price, which
                            uses the official rate, brought to the same unit so chart 3 can
                            compare the two)

    usd_official itself is kept exactly as WFP delivered it (per pack), for traceability.
    The official rate stayed at about 1,507.5 LBP until 2022 while the market rate rose, so in
    May 2022 WFP's dollar prices were about 19 times the market-rate price.
    """
    df = prices.copy()
    df["usd_market"] = df["price_per_unit_lbp"] / df["fx_lbp_per_usd"]
    df["usd_official_per_unit"] = df["usd_official"] / df["qty_in_std_unit"]
    log_rule("BR2 usd at market rate", df, "usd_market")
    log_rule("BR2 usd at official rate", df, "usd_official_per_unit")
    return df


def cpi_of_month(cpi: pd.DataFrame, month: str) -> float:
    """The CPI value of one month ("2019-01"), from the J2 table (month, cpi). Raises if absent."""
    row = cpi.loc[cpi["month"] == pd.Timestamp(f"{month}-01"), "cpi"]
    if len(row) != 1 or pd.isna(row.iloc[0]):
        raise ValueError(f"no CPI value for the base month {month}: BR3 cannot run")
    return float(row.iloc[0])


def br3_real_price(prices: pd.DataFrame, cpi: pd.DataFrame,
                   base_month: str = config.BASE_MONTH) -> pd.DataFrame:
    """BR3: the price per unit in LBP of the base month (January 2019 by default), i.e. with
    general inflation taken out: real = nominal x CPI(base_month) / CPI(month).
    `cpi` is the J2 table (month, cpi); the price's own CPI comes from J2 as column `cpi`.
    NULL when J2 found no CPI for that month.
    """
    base_cpi = cpi_of_month(cpi, base_month)
    df = prices.copy()
    df["real_price_lbp"] = df["price_per_unit_lbp"] * base_cpi / df["cpi"]
    log.info("rule BR3 | base month %s, CPI(base) = %.4f", base_month, base_cpi)
    log_rule("BR3 real price", df, "real_price_lbp")
    return df


def apply_price_rules(prices: pd.DataFrame, cpi: pd.DataFrame,
                      base_month: str = config.BASE_MONTH) -> pd.DataFrame:
    """BR1, then BR2, then BR3, on prices that already went through J1 and J2."""
    df = br1_price_per_unit(prices)
    df = br2_usd_market(df)
    df = br3_real_price(df, cpi, base_month)
    return df
