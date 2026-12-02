"""Source 1 (file, found through the HDX catalogue API): WFP food prices for Lebanon.

Also holds the reader for this file, because how to read it is a fact about the file:
older versions had a second line of HXL tags (#date, #adm1+name, ...); the current one
does not, and its line 2 is a real price (Akkar, August 2012). So a row is dropped only
if it really starts with "#", and the count is checked against the file itself.
"""
import io
import logging
from pathlib import Path

import pandas as pd

from src import config
from . import hdx
from .common import Extracted, count_csv_records

log = logging.getLogger(__name__)

SOURCE = "wfp"
FILENAME = "wfp_food_prices_lbn.csv"


def is_price_file(res: dict) -> bool:
    """The full price file, not the smaller QuickCharts copy HDX also lists."""
    return res.get("url", "").endswith("/" + FILENAME)


def extract(session, run_date: str, raw_dir: Path, force: bool = False) -> Extracted:
    return hdx.extract_file(session, source=SOURCE, dataset_id=config.WFP_DATASET,
                            pick=is_price_file, what="WFP price CSV", filename=FILENAME,
                            run_date=run_date, raw_dir=raw_dir, force=force)


def count_source_records(content: bytes) -> int:
    """Records in the file as the csv module sees them: every non-empty row after the header."""
    return count_csv_records(content)


def parse_csv(content: bytes) -> pd.DataFrame:
    """Read the file as text columns, drop a tag row only if one exists, check the count."""
    df = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig", dtype=str, keep_default_na=False)
    is_tag_row = df.iloc[:, 0].str.startswith("#")
    df = df[~is_tag_row].reset_index(drop=True)

    expected = count_source_records(content) - int(is_tag_row.sum())
    if len(df) != expected:
        raise ValueError(f"WFP parse lost rows: kept {len(df):,}, the file has {expected:,}")
    return df
