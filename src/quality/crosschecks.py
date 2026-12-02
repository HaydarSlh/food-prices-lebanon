"""Cross-checks between sources (plan, section 6: "logged, not tests").

They compare two sources that should agree. A disagreement is logged as a WARNING and the run
goes on: neither source is "wrong" for sure, but a person should look. Each function returns
its comparison table so the numbers can be shown in the report.

  FX         RTP's market rate for Beirut vs WFP's own unofficial rate for Beirut (monthly)
  inflation  IMF monthly CPI averaged per year -> yearly inflation, vs the World Bank's
             yearly inflation (FP.CPI.TOTL.ZG). Both come from CAS's index.
"""
import logging

import pandas as pd

from src import config

log = logging.getLogger(__name__)


def fx_rtp_vs_wfp(wfp_fx: pd.DataFrame, market_fx: pd.DataFrame,
                  market: str = config.FX_CROSSCHECK_MARKET,
                  max_gap: float = config.FX_CROSSCHECK_MAX_GAP) -> pd.DataFrame:
    """Compare the two unofficial rates month by month; warn on months more than max_gap apart.

    wfp_fx: staging side table (market_name, month, fx_wfp_lbp_per_usd).
    market_fx: staged RTP table (market_name, month, fx_lbp_per_usd).
    """
    wfp = wfp_fx[wfp_fx["market_name"] == market]
    both = wfp.merge(market_fx, on=["market_name", "month"], how="left", validate="one_to_one")
    both["gap"] = both["fx_lbp_per_usd"] / both["fx_wfp_lbp_per_usd"] - 1   # +0.02 = RTP 2% higher

    far = both[both["gap"].abs() > max_gap]
    log.info("crosscheck fx %s | %d months compared | %d without an RTP rate | largest gap %.2f%%",
             market, len(both), int(both["fx_lbp_per_usd"].isna().sum()), 100 * both["gap"].abs().max())
    for row in far.itertuples(index=False):
        log.warning("crosscheck fx %s | %s: RTP %.0f vs WFP %.0f (%+.1f%%)", market,
                    row.month.strftime("%Y-%m"), row.fx_lbp_per_usd, row.fx_wfp_lbp_per_usd, 100 * row.gap)
    return both


def inflation_imf_vs_worldbank(imf_cpi: pd.DataFrame, wb: pd.DataFrame,
                               max_pp: float = config.INFLATION_CROSSCHECK_MAX_PP) -> pd.DataFrame:
    """Yearly inflation from the IMF monthly CPI vs the World Bank's; warn above max_pp points.

    IMF side: average the 12 monthly values of each full year, then % change on the year before
    (the usual definition of yearly inflation). Years with fewer than 12 months are left out.
    """
    cpi = imf_cpi[imf_cpi["series"] == config.DEFLATOR_SERIES].copy()
    cpi["year"] = cpi["month"].dt.year
    yearly = cpi.groupby("year")["value"].agg(["mean", "size"])
    yearly = yearly[yearly["size"] == 12]                      # full years only
    yearly["imf_pct"] = yearly["mean"].pct_change() * 100

    wb_pct = wb[wb["indicator"] == "inflation_pct"].set_index("year")["value"].rename("wb_pct")
    both = yearly[["imf_pct"]].join(wb_pct, how="inner").dropna()
    both["diff_pp"] = both["imf_pct"] - both["wb_pct"]

    log.info("crosscheck inflation | %d years compared (%d to %d) | largest difference %.2f points",
             len(both), both.index.min(), both.index.max(), both["diff_pp"].abs().max())
    for year, row in both[both["diff_pp"].abs() > max_pp].iterrows():
        log.warning("crosscheck inflation | %d: IMF %.2f%% vs World Bank %.2f%% (%+.2f points)",
                    year, row["imf_pct"], row["wb_pct"], row["diff_pp"])
    return both.reset_index()
