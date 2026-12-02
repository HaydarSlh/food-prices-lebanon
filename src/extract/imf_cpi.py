"""Source 4 (API): IMF Consumer Price Index dataflow (IMF.STA,CPI), SDMX 2.1, Lebanon, monthly.

The numbers are CAS's own consumer price index (December 2013 = 100), which the IMF
republishes every month. CAS's website only offers its latest month (profiling, 2 Dec), so the
IMF API is where the monthly history can be read by a program. No key is needed.

One request per series (overall CPI and food CPI). The answer is XML, saved untouched (Week 3)
before it is read. It looks like this:

    <Series COUNTRY="LBN" COICOP_1999="_T" ...>
        <Obs TIME_PERIOD="2019-M01" OBS_VALUE="107.23" .../>
        ...
    </Series>

An answer with no series or no observations raises instead of becoming an empty table
(Week 1's quiet failure). Licence: IMF terms, reuse permitted with attribution.

Fallback (decision D9): if the request fails, the newest earlier saved answer is reused with
a WARNING (the CPI history changes little from one month to the next); if none exists, stop.
"""
import logging
from pathlib import Path
from xml.etree import ElementTree

import requests

from src import config
from .common import Extracted, polite_pause, record_provenance, save_raw

log = logging.getLogger(__name__)

SOURCE = "imf_cpi"


def local_name(tag: str) -> str:
    """'{http://...namespace...}Series' -> 'Series' (SDMX tags carry an XML namespace)."""
    return tag.split("}")[-1]


def count_obs_in_text(content: bytes) -> int:
    """Observations counted on the raw text, without the XML parser: the independent count
    that data test T1 compares with what parse_observations() read."""
    return content.count(b"<Obs ")


def parse_observations(content: bytes) -> list[dict]:
    """Return one dict per observation: {"TIME_PERIOD": "2019-M01", "OBS_VALUE": "107.23"}.

    Raises if the answer holds no series, more than one series, or no observations.
    """
    root = ElementTree.fromstring(content)
    series = [el for el in root.iter() if local_name(el.tag) == "Series"]
    if len(series) != 1:
        raise RuntimeError(f"IMF answer has {len(series)} series, expected exactly 1")
    observations = [dict(el.attrib) for el in series[0] if local_name(el.tag) == "Obs"]
    if not observations:
        raise RuntimeError("IMF answer has a series but no observations")
    return observations


def fetch_series(session, key: str, run_date: str, raw_dir: Path) -> Path:
    """GET one series, save the XML untouched, check it can be read, log a manifest line."""
    url = config.IMF_BASE.format(key=key)
    r = session.get(url, params={"startPeriod": config.IMF_START_PERIOD}, timeout=config.TIMEOUT)
    r.raise_for_status()  # a 404 means "no such series": our mistake, never retried
    path = save_raw(raw_dir, SOURCE, run_date, f"{key}.xml", r.content)  # saved before parsing
    n_obs = len(parse_observations(r.content))  # raises on an empty answer
    record_provenance(raw_dir, SOURCE, r.url, path, n_obs)
    log.info("extract imf_cpi %s: %d months -> %s", key, n_obs, path)
    return path


def is_readable(path: Path) -> bool:
    """True if a saved answer holds one series with at least one observation."""
    try:
        parse_observations(path.read_bytes())
        return True
    except (RuntimeError, ElementTree.ParseError):
        return False


def newest_saved_files(raw_dir: Path, run_date: str) -> list[Path]:
    """The fallback (decision D9): the newest earlier run whose saved IMF answers are all
    there and readable. This run's own folder is skipped: it may hold a half-written answer.
    Raises if there is none, which stops the run.
    """
    folder = Path(raw_dir) / SOURCE
    run_folders = sorted((d for d in folder.iterdir() if d.is_dir()), reverse=True) if folder.exists() else []
    for d in run_folders:                      # folder names are run dates: newest first
        if d.name == run_date:
            continue
        paths = [d / f"{key}.xml" for key in config.IMF_SERIES]
        if all(p.exists() and is_readable(p) for p in paths):
            return paths
    raise RuntimeError("IMF API failed and no complete saved IMF answer exists: stopping")


def extract(session, run_date: str, raw_dir: Path, force: bool = False) -> Extracted:
    # `force` is accepted so every extractor has the same signature; the API is always asked.
    try:
        paths = []
        for key in config.IMF_SERIES:
            paths.append(fetch_series(session, key, run_date, raw_dir))
            polite_pause()
        return Extracted(SOURCE, paths, config.IMF_BASE)
    except (requests.RequestException, RuntimeError, ElementTree.ParseError) as exc:
        # The session has already retried 429, 5xx and dropped connections by now.
        log.warning("extract imf_cpi: API request failed (%s: %s)", type(exc).__name__, exc)
        paths = newest_saved_files(raw_dir, run_date)
        log.warning("extract imf_cpi: FALLBACK, reusing the saved answers in %s", paths[0].parent)
        return Extracted(SOURCE, paths, config.IMF_BASE, reused=True)
