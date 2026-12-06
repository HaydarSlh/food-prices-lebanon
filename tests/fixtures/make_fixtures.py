"""Make the CI fixtures (plan section 11): small real samples of the four raw files.

    python tests/fixtures/make_fixtures.py

Reads the raw files of one run date in data/raw/ (never changes them) and writes
tests/fixtures/raw/<source>/<run date>/ with the same file names, so that
`run_pipeline.py --skip-extract --raw-dir tests/fixtures/raw` finds them like real saved files.

- WFP and RTP: only the lines we choose are kept, copied byte for byte (a real sample, not
  re-written by pandas). The header line is always kept.
- World Bank pages and IMF answers: small already, copied whole.

It also writes tests/fixtures/raw_bad/: the same sample plus 3 WFP rows that I made up on
purpose (not real data), each broken in one way. Data test T2 must quarantine all 3, and the
run must still succeed with the other rows (CI checks this with check_quarantine.py).
"""
import csv
import shutil
from pathlib import Path

RUN_DATE = "2026-12-01"
SOURCE_DIR = Path("data/raw")
FIXTURE_DIR = Path("tests/fixtures/raw")

MARKETS = {"Akkar", "Beirut"}                       # two governorates (two scopes + National)
FIRST_MONTH, LAST_MONTH = "2018-07", "2020-12"       # includes the base month, January 2019
FOOD = {"Eggs", "Oil (sunflower)", "Cabbage"}        # priced in January 2019 (base of the index)
NON_FOOD = {"Exchange rate (unofficial)",            # kept aside for the Beirut cross-check
            "Fuel (diesel)"}                         # out of scope: tests the row accounting
RTP_MARKETS = MARKETS | {"Market Average"}           # "Market Average" is out of scope in staging

# The bad-rows sample. Each made-up row is a copy of a real Akkar cabbage line with ONE thing
# broken. Their months are not in the good sample (Akkar cabbage has no September 2020 there),
# so no row can be mistaken for a copy of a real one.
BAD_DIR = Path("tests/fixtures/raw_bad")
WFP_FILE = "wfp/2026-12-01/wfp_food_prices_lbn.csv"
BAD_ROWS = [
    # price 0               -> T2 reason "price not > 0"
    "2020-09-15,Akkar,Akkar,Akkar,1684,34.53,36.08,vegetables and fruits,Cabbage,181,KG,actual,Retail,LBP,0,0.0\n",
    # unit "2 BOXES"        -> T2 reason "unit not in config/units.csv"
    "2021-01-15,Akkar,Akkar,Akkar,1684,34.53,36.08,vegetables and fruits,Cabbage,181,2 BOXES,actual,Retail,LBP,3000,1.99\n",
    # a date in 2031        -> T2 reason "month after the run month"
    "2031-01-15,Akkar,Akkar,Akkar,1684,34.53,36.08,vegetables and fruits,Cabbage,181,KG,actual,Retail,LBP,3000,1.99\n",
]


def keep_lines(source: Path, target: Path, keep) -> int:
    """Copy the header and every line for which keep(row) is True; return the lines kept."""
    lines = source.read_text(encoding="utf-8").splitlines(keepends=True)
    header = next(csv.reader([lines[0].lstrip("﻿")]))        # column names (without a BOM)
    kept = [line for line in lines[1:] if keep(dict(zip(header, next(csv.reader([line])))))]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(lines[0] + "".join(kept), encoding="utf-8", newline="")
    return len(kept)


def in_period(month: str) -> bool:
    return FIRST_MONTH <= month[:7] <= LAST_MONTH


def wfp_row(row: dict) -> bool:
    return (row["market"] in MARKETS and in_period(row["date"])
            and row["commodity"] in FOOD | NON_FOOD)


def rtp_row(row: dict) -> bool:
    return row["mkt_name"] in RTP_MARKETS and in_period(row["DATES"])


def main() -> None:
    plan = {"wfp": ("wfp_food_prices_lbn.csv", wfp_row),
            "rtp_fx": ("real-time-currency-prices-for-lebanon.csv", rtp_row)}
    for source, (name, keep) in plan.items():
        n = keep_lines(SOURCE_DIR / source / RUN_DATE / name, FIXTURE_DIR / source / RUN_DATE / name, keep)
        print(f"{source:9} {n:4d} lines kept")

    for source in ["worldbank", "imf_cpi"]:
        target = FIXTURE_DIR / source / RUN_DATE
        target.mkdir(parents=True, exist_ok=True)
        for path in sorted((SOURCE_DIR / source / RUN_DATE).iterdir()):
            shutil.copyfile(path, target / path.name)
            print(f"{source:9} copied {path.name}")

    make_bad_sample()


def make_bad_sample() -> None:
    """raw_bad/ = a copy of raw/ with the 3 made-up rows added at the end of the WFP file."""
    if BAD_DIR.exists():
        shutil.rmtree(BAD_DIR)                     # start clean, so an old file never stays
    shutil.copytree(FIXTURE_DIR, BAD_DIR)
    with open(BAD_DIR / WFP_FILE, "a", encoding="utf-8", newline="") as f:
        f.writelines(BAD_ROWS)
    print(f"raw_bad   {len(BAD_ROWS)} bad WFP rows added")


if __name__ == "__main__":
    main()
