"""Shared extraction helpers: one polite HTTP session, whole-file downloads,
raw files saved untouched, and a manifest line for every file saved.

Methods: Week 3 (timeouts, retries on 429/5xx only, back-off, save raw first),
Week 2 (provenance: URL, time, size, SHA-256), Week 4 (honest User-Agent).
"""
import csv
import hashlib
import io
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src import config

log = logging.getLogger(__name__)


@dataclass
class Extracted:
    """What one extractor hands to the next step: the raw files it saved (or reused)."""

    source: str
    paths: list[Path]
    url: str
    reused: bool = False                    # True when the source said "unchanged"
    state: dict = field(default_factory=dict)  # saved only after a successful publish


def make_session() -> requests.Session:
    """Session that retries 429 and 5xx with exponential back-off, honouring Retry-After.

    A 4xx other than 429 is our mistake (bad URL, bad parameter), so it is never retried.
    """
    retry = Retry(
        total=5,
        backoff_factor=1.0,  # waits 1 s, 2 s, 4 s, ...
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )
    s = requests.Session()
    s.headers["User-Agent"] = config.USER_AGENT
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def download(session: requests.Session, url: str, *, attempts: int = 4) -> bytes:
    """GET a whole file, retrying when the connection drops part-way through the body.

    The session's Retry handles connection set-up, 429 and 5xx. It cannot help once the
    headers are in and the body stops arriving, so a large file on a flaky link is
    retried here, and a body shorter than its Content-Length counts as a failure.
    """
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with session.get(url, timeout=config.DOWNLOAD_TIMEOUT, stream=True) as r:
                r.raise_for_status()
                expected = r.headers.get("Content-Length")
                body = bytearray()
                for chunk in r.iter_content(chunk_size=65536):
                    body.extend(chunk)
            if expected is not None and len(body) != int(expected):
                raise OSError(f"incomplete body: got {len(body):,} of {int(expected):,} bytes")
            return bytes(body)
        except (requests.RequestException, OSError) as exc:
            last_error = exc
            log.warning("download attempt %d/%d failed (%s: %s)", attempt, attempts, type(exc).__name__, exc)
            if attempt < attempts:
                time.sleep(2.0 * attempt)
    raise RuntimeError(f"download failed after {attempts} attempts: {url}") from last_error


def save_raw(raw_dir: Path, source: str, run_date: str, filename: str, content: bytes) -> Path:
    """Write the bytes untouched to <raw_dir>/<source>/<run_date>/<filename>.

    Raw files are never edited. Running the same date again replaces that date's files
    (Week 7: replace, never append), and other dates are never touched.
    """
    folder = Path(raw_dir) / source / run_date
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / filename
    path.write_bytes(content)
    return path


def record_provenance(raw_dir: Path, source: str, url: str, path: Path, n_records: int | None) -> None:
    """Append one manifest line per saved file (Week 2): where, when, how big, fingerprint."""
    data = Path(path).read_bytes()
    entry = {
        "source": source,
        "url": url,
        "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "file": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "n_records": n_records,
    }
    manifest = Path(raw_dir) / "manifest.jsonl"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def count_csv_records(content: bytes) -> int:
    """Records in a CSV file as the csv module sees them: every non-empty row after the header.

    Counted independently of pandas, so data test T1 can compare the two (Week 1: check
    that nothing was lost quietly).
    """
    rows = csv.reader(io.StringIO(content.decode("utf-8-sig")))
    next(rows)  # header
    return sum(1 for row in rows if row)


def polite_pause(seconds: float = 1.0) -> None:
    """Wait between requests to the same site (Week 4)."""
    time.sleep(seconds)
