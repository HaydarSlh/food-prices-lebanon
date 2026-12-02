"""Project settings in one place, so no step hides a constant of its own.

Paths can be overridden from the command line (run_pipeline.py --raw-dir / --db),
which is how CI runs the pipeline on the small samples in tests/fixtures/.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # reads .env if present; nothing secret is needed, only a contact email

# --- folders -------------------------------------------------------------------
RAW_DIR = Path("data/raw")
STATE_DIR = Path("data/state")
LOG_DIR = Path("logs")
DB_PATH = Path("data/warehouse/food_prices.duckdb")

# --- polite HTTP (Week 3 and Week 4) ---------------------------------------------
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "not-set@example.com")
USER_AGENT = f"DSC620-student-project/1.0 (LAU data engineering course; {CONTACT_EMAIL})"
TIMEOUT = 30          # seconds, for API calls and pages
DOWNLOAD_TIMEOUT = 120  # seconds, for whole files

# --- sources ---------------------------------------------------------------------
HDX_API = "https://data.humdata.org/api/3/action/package_show"
WFP_DATASET = "wfp-food-prices-for-lebanon"
RTP_DATASET = "lebanon-real-time-prices"
RTP_RESOURCE_NAME = "Real Time Currency Prices for Lebanon"

WB_BASE = "https://api.worldbank.org/v2/country/{country}/indicator/{indicator}"
WB_COUNTRY = "LBN"
WB_YEARS = "2000:2025"
WB_PER_PAGE = 20  # small on purpose, so pagination is exercised
WB_INDICATORS = {
    "FP.CPI.TOTL": "cpi_level_2010_100",
    "FP.CPI.TOTL.ZG": "inflation_pct",
    "PA.NUS.FCRF": "official_rate_lbp_per_usd",
}

# IMF CPI dataflow (SDMX 2.1): Lebanon's monthly CPI as compiled by CAS, December 2013 = 100.
# Series key = COUNTRY.INDEX_TYPE.COICOP.TRANSFORMATION.FREQUENCY
IMF_BASE = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,CPI/{key}"
IMF_SERIES = {
    "LBN.CPI._T.IX.M": "cpi_all",     # all items, index, monthly
    "LBN.CPI.CP01.IX.M": "cpi_food",  # COICOP 01: food and non-alcoholic beverages
}
IMF_START_PERIOD = "2012-01"  # the same first month as data test T2 (MIN_MONTH)

# --- staging (Week 5) ----------------------------------------------------------------
UNITS_FILE = Path("config/units.csv")        # raw WFP unit -> (quantity, standard unit)
WFP_OUT_OF_SCOPE_CATEGORY = "non-food"      # fuels and the exchange rate: not food prices
WFP_FX_COMMODITY = "Exchange rate (unofficial)"  # kept aside for the Beirut cross-check
RTP_OUT_OF_SCOPE_MARKET = "Market Average"  # not a WFP market
OUTLIER_RATIO = 5   # a price more than 5x, or less than 1/5 of, the previous month is flagged

# --- data tests (Week 5) --------------------------------------------------------------
MIN_MONTH = "2012-01"  # T2: no usable price is older than this

# --- business rules ----------------------------------------------------------------
BASE_MONTH = "2019-01"  # every index = 100 in this month
DEFLATOR_SERIES = "cpi_all"  # BR3 deflates prices by the all-items CPI (series name from IMF_SERIES)
MAX_UNMATCHED_LOGGED = 20    # anti-join report: how many unmatched keys to print in the log
NATIONAL_SCOPE = "National"  # mart_food_index: the scope that covers every market

# --- logged cross-checks (section 6: logged, not tests) ----------------------------------
FX_CROSSCHECK_MARKET = "Beirut"   # WFP publishes its own unofficial rate for Beirut only
FX_CROSSCHECK_MAX_GAP = 0.10      # warn if RTP and WFP's rate differ by more than 10%
INFLATION_CROSSCHECK_MAX_PP = 0.5  # warn if IMF and World Bank yearly inflation differ by more
                                   # than 0.5 percentage points (both are CAS's index: should match)

# --- warehouse (section 7) ------------------------------------------------------------------
PUBLISH_MIN_RATIO = 0.95  # stop before replacing if the new fact_price has < 95% of the old rows
