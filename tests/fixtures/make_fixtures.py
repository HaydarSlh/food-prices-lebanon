"""Make the CI fixtures (plan section 11): small real samples of the four raw files.

    python tests/fixtures/make_fixtures.py

Reads the raw files of one run date in data/raw/ (never changes them) and writes
tests/fixtures/raw/<source>/<run date>/ with the same file names, so that
`run_pipeline.py --skip-extract --raw-dir tests/fixtures/raw` finds them like real saved files.

- WFP and RTP: only the lines we choose are kept, copied byte for byte (a real sample, not
  re-written by pandas). The header line is always kept.
- World Bank pages and IMF answers: small already, copied whole.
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


if __name__ == "__main__":
    main()
