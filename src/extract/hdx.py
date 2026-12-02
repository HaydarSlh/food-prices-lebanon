"""Files published on HDX (data.humdata.org), found through its CKAN catalogue API.

Both WFP food prices and the World Bank exchange rates live on HDX, so the logic
is written once here:

1. Ask the catalogue (`package_show`) for the dataset: it lists each file with its
   URL and its `last_modified` time.
2. If that time equals the one saved after our last successful run, and the file we
   saved then still exists, reuse it: nothing changed, nothing to download.
   (Week 4's watermark idea, applied to a file. The new time is saved only after the
   run publishes, so a failed run never moves it forward.)
3. Otherwise download the file and save it untouched.
"""
import json
import logging
from pathlib import Path
from typing import Callable

from src import config
from .common import Extracted, download, polite_pause, record_provenance, save_raw

log = logging.getLogger(__name__)


def get_resources(session, dataset_id: str) -> list[dict]:
    r = session.get(config.HDX_API, params={"id": dataset_id}, timeout=config.TIMEOUT)
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        raise RuntimeError(f"HDX catalogue refused dataset {dataset_id}: {body.get('error')}")
    return body["result"]["resources"]


def find_resource(resources: list[dict], pick: Callable[[dict], bool], what: str) -> dict:
    matches = [res for res in resources if pick(res)]
    if len(matches) != 1:
        names = [res.get("name") for res in resources]
        raise RuntimeError(f"expected exactly one {what} on HDX, found {len(matches)} among {names}")
    return matches[0]


def _state_file(source: str) -> Path:
    return Path(config.STATE_DIR) / f"hdx_{source}.json"


def load_state(source: str) -> dict:
    f = _state_file(source)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_state(source: str, state: dict) -> None:
    """Called by the pipeline only after publish succeeded."""
    f = _state_file(source)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(state, indent=2), encoding="utf-8")


def extract_file(session, *, source: str, dataset_id: str, pick: Callable[[dict], bool],
                 what: str, filename: str, run_date: str, raw_dir: Path,
                 force: bool = False) -> Extracted:
    res = find_resource(get_resources(session, dataset_id), pick, what)
    last_modified = res.get("last_modified")
    previous = load_state(source)

    if (not force and previous.get("last_modified") == last_modified
            and Path(previous.get("path", "")).exists()):
        log.info("extract %s: unchanged on HDX since %s, reusing %s", source, last_modified, previous["path"])
        return Extracted(source, [Path(previous["path"])], res["url"], reused=True, state=previous)

    polite_pause()
    content = download(session, res["url"])
    path = save_raw(raw_dir, source, run_date, filename, content)
    record_provenance(raw_dir, source, res["url"], path, n_records=None)
    log.info("extract %s: downloaded %s bytes (HDX last_modified %s) -> %s",
             source, f"{len(content):,}", last_modified, path)
    return Extracted(source, [path], res["url"], state={"last_modified": last_modified, "path": str(path)})
