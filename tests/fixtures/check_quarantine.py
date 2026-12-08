"""CI check of the quarantine path (data test T2), on the bad-rows sample tests/fixtures/raw_bad.

    python run_pipeline.py --skip-extract --raw-dir tests/fixtures/raw_bad --db ci_bad.duckdb
    python tests/fixtures/check_quarantine.py ci_bad.duckdb

The sample has 3 made-up WFP rows, each broken in one way (see make_fixtures.py). This script
reads the warehouse of that run and fails (exit code 1) unless:
  - the run succeeded: bad rows must not stop the pipeline;
  - run_log says exactly 3 rows were quarantined, and the row accounting adds up
    (201 raw = 130 loaded + 3 quarantined + 68 out of scope + 0 copies);
  - the quarantine table holds the 3 rows, each with the expected reason.
The file name does not start with "test_", so pytest does not collect it: the 4 unit tests
stay the 4 unit tests of the plan.
"""
import sys

import duckdb

EXPECTED_REASONS = {"price not > 0", "unit not in config/units.csv", "month after the run month"}
EXPECTED_ACCOUNTING = (201, 130, 3, 68, 0)   # raw, loaded, quarantined, out of scope, copies


def main(db_path: str) -> int:
    con = duckdb.connect(db_path, read_only=True)
    try:
        # the last run in run_log (the one just made)
        status, loaded, quarantined, out_of_scope, copies = con.execute("""
            SELECT status, rows_loaded, rows_quarantined, rows_out_of_scope, rows_duplicate
            FROM run_log ORDER BY started_at DESC LIMIT 1""").fetchone()
        reasons = [r for (r,) in con.execute("SELECT reason FROM quarantine ORDER BY month").fetchall()]
    finally:
        con.close()

    raw = loaded + quarantined + out_of_scope + copies
    print(f"run status: {status}")
    print(f"row accounting: raw {raw} = loaded {loaded} + quarantined {quarantined} "
          f"+ out of scope {out_of_scope} + copies {copies}")
    print(f"quarantine reasons: {reasons}")

    problems = []
    if status != "success":
        problems.append(f"the run should succeed, but its status is {status!r}")
    if (raw, loaded, quarantined, out_of_scope, copies) != EXPECTED_ACCOUNTING:
        problems.append(f"row accounting should be {EXPECTED_ACCOUNTING}")
    if set(reasons) != EXPECTED_REASONS or len(reasons) != 3:
        problems.append(f"quarantine should hold 3 rows with the reasons {sorted(EXPECTED_REASONS)}")

    for p in problems:
        print(f"FAIL: {p}")
    if not problems:
        print("OK: the 3 bad rows were quarantined and the run went on")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "ci_bad.duckdb"))
