"""Source 3 (API): World Bank Indicators API, Lebanon, yearly.

  FP.CPI.TOTL      CPI level (2010 = 100): the yearly cross-check for the IMF monthly CPI
  FP.CPI.TOTL.ZG   inflation, consumer prices (annual %)
  PA.NUS.FCRF      official exchange rate (LBP per US$): shows how far the peg lagged

The API is paginated: element 0 of each response says how many pages there are, element 1
holds the records. An error comes back as a single object with a "message" field, which
must raise instead of being read as data (Week 1's quiet failure). Each page is saved
untouched before it is parsed (Week 3).
"""
import json
import logging
from pathlib import Path

from src import config
from .common import Extracted, polite_pause, record_provenance, save_raw

log = logging.getLogger(__name__)

SOURCE = "worldbank"


def parse_page(content: bytes) -> tuple[int, list[dict]]:
    """Return (number of pages, records) or raise if the API answered with an error."""
    body = json.loads(content)
    if not isinstance(body, list) or len(body) < 2 or "pages" not in body[0]:
        raise RuntimeError(f"World Bank API error: {body}")
    return int(body[0]["pages"]), body[1] or []


def fetch_indicator(session, indicator: str, run_date: str, raw_dir: Path) -> list[Path]:
    url = config.WB_BASE.format(country=config.WB_COUNTRY, indicator=indicator)
    paths, page, pages = [], 1, 1
    while page <= pages:
        params = {"format": "json", "date": config.WB_YEARS, "per_page": config.WB_PER_PAGE, "page": page}
        r = session.get(url, params=params, timeout=config.TIMEOUT)
        r.raise_for_status()
        path = save_raw(raw_dir, SOURCE, run_date, f"{indicator}_p{page}.json", r.content)
        pages, records = parse_page(r.content)
        record_provenance(raw_dir, SOURCE, r.url, path, len(records))
        paths.append(path)
        page += 1
        polite_pause(0.5)
    log.info("extract worldbank %s: %d page(s)", indicator, len(paths))
    return paths


def extract(session, run_date: str, raw_dir: Path, force: bool = False) -> Extracted:
    paths = []
    for indicator in config.WB_INDICATORS:
        paths += fetch_indicator(session, indicator, run_date, raw_dir)
    return Extracted(SOURCE, paths, config.WB_BASE)
