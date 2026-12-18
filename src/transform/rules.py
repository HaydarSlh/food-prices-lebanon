"""Business rules (Week 6): the project's own definitions, written once, documented in
docs/business_rules.md. Each rule is one small function that adds one column and logs it.

Parameters such as the base month are arguments: nothing here reads the clock, so the same
input always gives the same output (Week 7).

  BR1  price_per_unit_lbp = price_lbp / qty_in_std_unit
  BR2  usd_market         = price_per_unit_lbp / fx_lbp_per_usd
       usd_official_per_unit = usd_official / qty_in_std_unit
  BR3  real_price_lbp     = price_per_unit_lbp x CPI(base_month) / CPI(month)
  BR4  indices, base month = 100: CPI and food CPI index, exchange-rate index (simple
       ratios to the base month) and the chained food index (section 5.4 of the plan)
  BR5  median over markets of usd_market and usd_official_per_unit, per commodity and month
"""
import logging

import numpy as np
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


# --- BR4: indices, base month = 100 -------------------------------------------------------

def month_of(month: str) -> pd.Timestamp:
    """Turn a month written "2019-01" into the Timestamp 2019-01-01."""
    return pd.Timestamp(f"{month}-01")


def index_to_base(values: pd.Series, months: pd.Series, base_month: str) -> pd.Series:
    """A simple (not chained) index: value / value(base_month) x 100. Raises if the base is missing."""
    base = values[months == month_of(base_month)]
    if len(base) != 1 or pd.isna(base.iloc[0]):
        raise ValueError(f"no value for the base month {base_month}: the index cannot be computed")
    return values / base.iloc[0] * 100


def br4_cpi_indices(imf_cpi: pd.DataFrame, base_month: str = config.BASE_MONTH) -> pd.DataFrame:
    """BR4 for the CPI: one row per month with cpi (all items), cpi_index and food_cpi_index,
    both = 100 in the base month. `imf_cpi` is the staged IMF table (month, series, value).
    """
    wide = imf_cpi.pivot(index="month", columns="series", values="value").reset_index()
    out = pd.DataFrame({"month": wide["month"], "cpi": wide["cpi_all"]})
    out["cpi_index"] = index_to_base(wide["cpi_all"], wide["month"], base_month)
    out["food_cpi_index"] = index_to_base(wide["cpi_food"], wide["month"], base_month)
    log.info("rule BR4 cpi index | %d months | base %s", len(out), base_month)
    return out


def br4_fx_index(market_fx: pd.DataFrame, base_month: str = config.BASE_MONTH) -> pd.DataFrame:
    """BR4 for the exchange rate: one national rate per month and fx_index = 100 in the base month.

    RTP gives the same rate to all 27 markets every month (profiling), so the national rate is
    the median over markets; the largest spread between markets is logged to show that.
    """
    by_month = market_fx.groupby("month")["fx_lbp_per_usd"]
    out = by_month.median().rename("fx_lbp_per_usd").reset_index()
    spread = (by_month.max() / by_month.min() - 1).max()
    out["fx_index"] = index_to_base(out["fx_lbp_per_usd"], out["month"], base_month)
    log.info("rule BR4 fx index | %d months | base %s | largest spread between markets in a month: %.2f%%",
             len(out), base_month, 100 * spread)
    return out


def chained_index(prices: pd.DataFrame, base_month: str, as_of: str) -> pd.DataFrame:
    """BR4, the chained food index for ONE scope (plan, section 5.4), from base_month to as_of.

    `prices` holds the rows of the scope only (one governorate or all markets), with
    market_id, commodity, month, price_per_unit_lbp. For each month t:
      1. pairs = every (market, commodity) priced in t AND in the last month that has an index;
      2. change of a pair = price(t) / price(that month);
      3. per commodity: geometric mean of its pairs' changes;
      4. month change = geometric mean over commodities;
      5. index(t) = index(last month with an index) x month change; index(base_month) = 100;
      6. no pairs -> index NULL, and the next month is compared with the last month that has one.
    Only changes of the same commodity in the same market enter, never price levels, so a
    commodity appearing or disappearing causes no jump. The geometric mean is
    exp(mean(log(change))), which treats a rise and the equal fall symmetrically.
    Returns month, food_index, n_pairs, n_commodities (pairs used for the change INTO month t;
    NULL in the base month, which has no change).
    """
    months = pd.date_range(month_of(base_month), month_of(as_of), freq="MS")
    if not (prices["month"] == months[0]).any():
        # no price in the base month: the chain cannot start, every month stays NULL
        return pd.DataFrame({"month": months, "food_index": float("nan"),
                             "n_pairs": pd.array([pd.NA] * len(months), dtype="Int64"),
                             "n_commodities": pd.array([pd.NA] * len(months), dtype="Int64")})
    # one row per month, one column per (market, commodity); pivot raises on a duplicate key
    wide = prices.pivot(index="month", columns=["market_id", "commodity"], values="price_per_unit_lbp")
    wide = wide.reindex(months)  # months with no price at all become empty rows

    # Plain NumPy arrays inside the loop: the same steps, without pandas' per-call overhead
    # (the national series has about 1,000 columns and 92 months).
    price = wide.to_numpy()                                   # price[month i, column j]
    commodity_code, commodity_names = pd.factorize(wide.columns.get_level_values("commodity"))
    n_names = len(commodity_names)                            # column j is commodity commodity_code[j]

    rows = []
    last_i, last_index = None, None   # the last month that has an index, and its value
    for i, t in enumerate(months):
        index, n_pairs, n_commodities = None, None, None
        if i == 0:
            index = 100.0                                     # the base month (it has prices: checked above)
        elif last_i is not None:
            change = price[i] / price[last_i]                 # steps 1-2; NaN unless priced in both months
            matched = ~np.isnan(change)
            if matched.any():
                log_change = np.log(change[matched])
                codes = commodity_code[matched]
                # step 3, in logs: mean per commodity = sum of its log changes / its number of pairs
                sum_per_commodity = np.bincount(codes, weights=log_change, minlength=n_names)
                pairs_per_commodity = np.bincount(codes, minlength=n_names)
                has_pairs = pairs_per_commodity > 0
                mean_per_commodity = sum_per_commodity[has_pairs] / pairs_per_commodity[has_pairs]
                # steps 4-5: mean over commodities, back from logs, chained on the last index
                index = last_index * float(np.exp(mean_per_commodity.mean()))
                n_pairs, n_commodities = int(matched.sum()), int(has_pairs.sum())
        if index is not None:
            last_i, last_index = i, index
        rows.append({"month": t, "food_index": index, "n_pairs": n_pairs, "n_commodities": n_commodities})

    out = pd.DataFrame(rows)
    out["food_index"] = out["food_index"].astype(float)
    out["n_pairs"] = out["n_pairs"].astype("Int64")
    out["n_commodities"] = out["n_commodities"].astype("Int64")
    return out


def br4_food_index_mart(prices: pd.DataFrame, base_month: str = config.BASE_MONTH,
                        as_of: str | None = None) -> pd.DataFrame:
    """mart_food_index: the chained "All food" index for each scope (decision D13, option D).

    scope = config.NATIONAL_SCOPE (all markets) or one of the 8 governorates; every food
    commodity of the scope enters the chain. There are no single-commodity indices: the
    dashboard's commodity filter shows prices (chart 3), not an index.
    The national index runs its own chain over all markets: it is never an average of the
    governorate indices. `as_of` (last month, "YYYY-MM") defaults to the newest price month.
    Returns scope, month, food_index, n_pairs, n_commodities.
    """
    if as_of is None:
        as_of = prices["month"].max().strftime("%Y-%m")
    scopes = [(config.NATIONAL_SCOPE, prices)]
    scopes += [(g, prices[prices["governorate"] == g]) for g in sorted(prices["governorate"].unique())]

    parts = []
    for scope, in_scope in scopes:
        idx = chained_index(in_scope, base_month, as_of)
        idx.insert(0, "scope", scope)
        n_null = int(idx["food_index"].isna().sum())
        level = logging.WARNING if n_null else logging.INFO
        log.log(level, "rule BR4 food index | %-17s | %d months | %d NULL", scope, len(idx), n_null)
        parts.append(idx)
    mart = pd.concat(parts, ignore_index=True)
    log.info("rule BR4 food index | %d scopes | %d rows | %s to %s", len(parts), len(mart), base_month, as_of)
    return mart


# --- BR5: one dollar price per commodity and month, across markets (chart 3) -------------------

def br5_commodity_price(prices: pd.DataFrame) -> pd.DataFrame:
    """BR5: for each commodity and month, the MEDIAN over markets of usd_market and of
    usd_official_per_unit (both US$ per standard unit, from BR2), and n_markets, the number of
    markets that priced the commodity that month.

    The median, not the mean: a wrong price in a minority of markets does not move it. It cannot
    correct a month in which most markets jump together, as tomato paste in April 2021 (21 of 22
    markets about 10 times March and May): such months stay visible in chart 3, and their rows
    are flagged is_outlier in fact_price. A market without a value (NULL) is left out of the median.
    Returns commodity, month, median_usd_market, median_usd_official_per_unit, n_markets;
    one row per (commodity, month).
    """
    out = (prices.groupby(["commodity", "month"])
                 .agg(median_usd_market=("usd_market", "median"),
                      median_usd_official_per_unit=("usd_official_per_unit", "median"),
                      n_markets=("market_id", "nunique"))
                 .reset_index())
    log.info("rule BR5 commodity price | %d commodities | %d rows (commodity x month) | markets per row %d to %d",
             out["commodity"].nunique(), len(out), out["n_markets"].min(), out["n_markets"].max())
    return out
