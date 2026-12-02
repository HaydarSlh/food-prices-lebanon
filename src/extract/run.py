"""Extract step: run the four extractors for one run date.

run_pipeline.py calls extract_all(). This module can also be run alone, to pull the
data without building anything:

    python -m src.extract.run --run-date 2026-12-01
"""
import argparse
import logging
from pathlib import Path

from src import config
from src.runtime import default_run_date, setup_logging, with_retries
from . import imf_cpi, rtp_fx, wfp_prices, worldbank
from .common import Extracted, make_session

log = logging.getLogger(__name__)

EXTRACTORS = {
    "wfp": wfp_prices.extract,
    "rtp_fx": rtp_fx.extract,
    "worldbank": worldbank.extract,
    "imf_cpi": imf_cpi.extract,
}


def extract_all(run_date: str, raw_dir: Path = config.RAW_DIR, force: bool = False) -> dict[str, Extracted]:
    session = make_session()
    results = {}
    for name, extractor in EXTRACTORS.items():
        results[name] = with_retries(extractor, session, run_date, Path(raw_dir), force)
    return results


def saved_files(folder: Path, source: str) -> list[Path] | None:
    """The files of `source` saved in one run-date folder, or None if the set is incomplete."""
    if source == "worldbank":
        # every indicator needs at least its first page; T1 later checks that no page is missing
        paths = sorted(folder.glob("*_p*.json"))
        complete = all((folder / f"{indicator}_p1.json").exists() for indicator in config.WB_INDICATORS)
        return paths if complete else None
    names = {
        "wfp": [wfp_prices.FILENAME],
        "rtp_fx": [rtp_fx.FILENAME],
        "imf_cpi": [f"{key}.xml" for key in config.IMF_SERIES],
    }[source]
    paths = [folder / name for name in names]
    return paths if all(p.exists() for p in paths) else None


def newest_saved(raw_dir: Path = config.RAW_DIR) -> dict[str, Extracted]:
    """--skip-extract: for each source, the newest run-date folder with a complete set of files.
    No network at all (demo safety, CI, the dashboard's Run button). Raises if a source has none.
    """
    results = {}
    for source in EXTRACTORS:
        source_dir = Path(raw_dir) / source
        folders = sorted((d for d in source_dir.iterdir() if d.is_dir()), reverse=True) if source_dir.exists() else []
        found = None
        for folder in folders:                      # folder names are run dates: newest first
            paths = saved_files(folder, source)
            if paths:
                found = folder, paths
                break
        if found is None:
            raise FileNotFoundError(f"--skip-extract: no complete saved files for {source} in {source_dir}")
        folder, paths = found
        log.info("skip-extract %-9s using saved files of %s", source, folder.name)
        results[source] = Extracted(source, paths, str(folder), reused=True)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract the four sources for one run date.")
    parser.add_argument("--run-date", default=default_run_date(), help="YYYY-MM-DD (default: yesterday)")
    parser.add_argument("--raw-dir", default=str(config.RAW_DIR))
    parser.add_argument("--force-download", action="store_true", help="ignore HDX's 'unchanged' check")
    args = parser.parse_args()

    setup_logging(config.LOG_DIR, f"extract_{args.run_date}")
    for name, result in extract_all(args.run_date, Path(args.raw_dir), args.force_download).items():
        status = "reused saved file" if result.reused else "downloaded"
        log.info("%-9s %s: %s", name, status, ", ".join(str(p) for p in result.paths))


if __name__ == "__main__":
    main()
