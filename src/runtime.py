"""Run-level helpers shared by run_pipeline.py and the extract-only command (Week 7):
the log format, the two places that read the clock (run date; record timestamps), and step-level retries.
"""
import logging
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

log = logging.getLogger(__name__)

# Temporary errors: it may work in a minute. Anything else (a failed test, a 404,
# a bug in our code) stops the run at once (Week 7 slide 13).
TEMPORARY = (requests.ConnectionError, requests.Timeout, ConnectionError, TimeoutError)


def default_run_date() -> str:
    """Yesterday. The only line that reads the clock to decide WHAT to process (Week 7 slide 10)."""
    return (date.today() - timedelta(days=1)).isoformat()


def now_timestamp() -> str:
    """The current time, only to RECORD when something happened (run_log started_at and
    finished_at, quarantined_at). Never used to decide what data to process: that is the run date.
    """
    return datetime.now().isoformat(timespec="seconds")


def setup_logging(log_dir: Path, run_date: str) -> Path:
    """`timestamp LEVEL message` to the screen and to logs/run_<run_date>.log (Week 7 slide 6)."""
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"run_{run_date}.log"
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.INFO)
    for handler in (logging.StreamHandler(), logging.FileHandler(log_file, mode="w", encoding="utf-8")):
        handler.setFormatter(fmt)
        root.addHandler(handler)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    return log_file


def with_retries(step, *args, attempts: int = 3, wait: float = 2, **kwargs):
    """Run step(*args); on a temporary error wait 2 s, then 4 s, ...; give up after `attempts`."""
    for attempt in range(1, attempts + 1):
        try:
            return step(*args, **kwargs)
        except TEMPORARY as e:
            if attempt == attempts:
                raise  # give up: the run fails and is recorded
            log.warning("%s failed (%s): attempt %d/%d, retrying in %d s",
                        getattr(step, "__name__", "step"), e, attempt, attempts, wait)
            time.sleep(wait)
            wait *= 2
