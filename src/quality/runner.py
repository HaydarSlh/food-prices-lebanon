"""The quality runner (Week 5): applies each test's severity and keeps the records.

  Stop        any failing row stops the run (raise DataTestFailed)
  Quarantine  failing rows are taken out of the table and kept, with a reason, in the
              `quarantine` table; the run continues with the rest

Every test, passed or not, adds one line to `dq_test_results`
(run_date, test, severity, rows_failed, status). The pipeline writes both tables to the
warehouse, also when a Stop test fails, so the failure can be seen on the Pipeline tab.
"""
import logging

import pandas as pd

from . import checks

log = logging.getLogger(__name__)

STOP = "Stop"
QUARANTINE = "Quarantine"


class DataTestFailed(Exception):
    """A Stop test failed: the run must not publish."""


class QualityRunner:
    def __init__(self, run_date: str, checked_at: str):
        # checked_at is passed in by the pipeline (its start time), so this module
        # never reads the clock itself.
        self.run_date = run_date
        self.checked_at = checked_at
        self.results: list[dict] = []
        self.quarantined: list[pd.DataFrame] = []

    def _record(self, test: str, severity: str, failing: pd.DataFrame) -> None:
        n = len(failing)
        if n == 0:
            status = "pass"
        elif severity == STOP:
            status = "fail"
        else:
            status = "quarantined"
        self.results.append({"run_date": self.run_date, "test": test, "severity": severity,
                             "rows_failed": n, "status": status})
        level = logging.INFO if status == "pass" else logging.WARNING
        log.log(level, "test %-28s %-10s rows failed %6s -> %s", test, severity, f"{n:,}", status)

    def stop_on(self, test: str, failing: pd.DataFrame) -> None:
        """Severity Stop: record the result, and raise if anything failed."""
        self._record(test, STOP, failing)
        if len(failing):
            log.error("test %s failed; first failing rows:\n%s", test, failing.head(10).to_string())
            raise DataTestFailed(f"{test}: {len(failing):,} failing rows")

    def quarantine(self, test: str, table: pd.DataFrame, failing: pd.DataFrame) -> pd.DataFrame:
        """Severity Quarantine: move the failing rows to quarantine; return the rest."""
        self._record(test, QUARANTINE, failing)
        if len(failing):
            q = failing.copy()
            q["test_name"] = test
            q["quarantined_at"] = self.checked_at
            q["run_date"] = self.run_date
            self.quarantined.append(q)
        kept = table.drop(index=failing.index)
        assert len(kept) + len(failing) == len(table), "quarantine lost rows"
        return kept

    def results_table(self) -> pd.DataFrame:
        return pd.DataFrame(self.results, columns=["run_date", "test", "severity", "rows_failed", "status"])

    def quarantine_table(self) -> pd.DataFrame:
        return pd.concat(self.quarantined, ignore_index=True) if self.quarantined else pd.DataFrame()


def run_staging_tests(staged: dict, runner: QualityRunner) -> pd.DataFrame:
    """T1 on every staged source, then T2 and T3 on the WFP prices.

    `staged` maps source name -> staging.Staged. Returns the WFP prices that passed T2.
    """
    for name, s in staged.items():
        runner.stop_on(f"T1 record count ({name})", checks.t1_record_count(s))

    wfp = staged["wfp"].table
    prices = runner.quarantine("T2 usable price", wfp, checks.t2_usable_price(wfp, runner.run_date))
    runner.stop_on("T3 one unit per commodity", checks.t3_one_std_unit(prices))
    log.info("tests: %s WFP rows passed, %s quarantined", f"{len(prices):,}", f"{len(wfp) - len(prices):,}")
    return prices
