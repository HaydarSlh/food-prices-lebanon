"""Source 2 (file, found through the HDX catalogue API): World Bank Real Time Prices,
Lebanon: modelled monthly market (unofficial) exchange rates for WFP's 27 markets.

Recommended by the instructor (email of 16 November 2026), licence CC BY.
"""
import logging
from pathlib import Path

from src import config
from . import hdx
from .common import Extracted

log = logging.getLogger(__name__)

SOURCE = "rtp_fx"
FILENAME = "real-time-currency-prices-for-lebanon.csv"


def is_currency_file(res: dict) -> bool:
    return res.get("name") == config.RTP_RESOURCE_NAME


def extract(session, run_date: str, raw_dir: Path, force: bool = False) -> Extracted:
    return hdx.extract_file(session, source=SOURCE, dataset_id=config.RTP_DATASET,
                            pick=is_currency_file, what="currency file", filename=FILENAME,
                            run_date=run_date, raw_dir=raw_dir, force=force)
