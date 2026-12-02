"""The Run button of the Pipeline tab (plan section 9). Local use only.

It starts `python run_pipeline.py --run-date ... [--skip-extract]` as a separate process, so the
dashboard keeps answering while the pipeline runs. A lock file (data/state/run.lock) makes
sure only one run goes at a time. The dashboard then reads the run's log file every second.
"""
import subprocess
import sys
from datetime import date
from pathlib import Path

from src import config

LOCK_FILE = config.STATE_DIR / "run.lock"
REPO_ROOT = Path(__file__).resolve().parent.parent

# the run started by this dashboard: the process and its run date (one at a time, local use)
current = {"process": None, "run_date": None}


def is_running() -> bool:
    """True while the run started from this dashboard has not ended."""
    return current["process"] is not None and current["process"].poll() is None


def start(run_date: str, skip_extract: bool) -> str | None:
    """Start the pipeline. Returns None if it started, or a message saying why it did not."""
    try:
        date.fromisoformat(run_date)                      # only a real YYYY-MM-DD reaches the command
    except (TypeError, ValueError):
        return "Pick a run date first."

    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        # mode "x" creates the file and fails if it already exists: two runs can never both start
        with open(LOCK_FILE, "x", encoding="utf-8") as lock:
            lock.write(f"run date {run_date}\n")
    except FileExistsError:
        return (f"A run is already going on (lock file {LOCK_FILE}). If no run is going on, "
                "a previous run was interrupted: delete the lock file and try again.")

    command = [sys.executable, "run_pipeline.py", "--run-date", run_date]
    if skip_extract:
        command.append("--skip-extract")
    # the pipeline writes everything to logs/run_<run date>.log, so its screen output is not kept
    current["process"] = subprocess.Popen(command, cwd=REPO_ROOT,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    current["run_date"] = run_date
    return None


def finish() -> int | None:
    """None while the run goes on. Once it has ended: remove the lock file, forget the process
    and return its exit code (0 = success, 1 = failed)."""
    process = current["process"]
    if process is None or process.poll() is None:
        return None
    LOCK_FILE.unlink(missing_ok=True)
    current["process"] = None
    return process.returncode


def log_tail(run_date: str, lines: int = 40) -> str:
    """The last `lines` lines of logs/run_<run date>.log, or a note if it does not exist yet."""
    log_file = config.LOG_DIR / f"run_{run_date}.log"
    if not log_file.exists():
        return f"(no log yet: {log_file})"
    text = log_file.read_text(encoding="utf-8", errors="replace")
    return "\n".join(text.splitlines()[-lines:])
