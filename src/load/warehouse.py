"""Publish to the DuckDB warehouse (Week 7: idempotent loads).

publish() replaces the warehouse tables, never appends to them:
  0. each table must have exactly the columns of star.TABLE_COLUMNS (the schema);
  1. the new tables are registered in DuckDB (not yet stored);
  2. data tests T4 and T5 run on them (severity Stop): a failure stops before any change;
  3. guard: if the new fact_price has fewer than PUBLISH_MIN_RATIO (95%) of the stored one's
     rows, stop (a half-downloaded source must not wipe the warehouse);
  4. new markets or commodities, not seen in the stored dimensions, are logged;
  5. all tables are replaced inside ONE transaction: either every table is new, or, if
     anything fails, ROLLBACK leaves every previous table exactly as it was.
Running it twice on the same input gives the same tables (same rows, same keys).

record_run() appends one row per run to run_log (success or failure).
record_quality() stores the operations tables dq_test_results and quarantine. They keep
every run's history, one run date at a time: this run date's rows are deleted, then inserted,
so running the same date twice does not duplicate them.
"""
import logging
from pathlib import Path

import duckdb
import pandas as pd

from src import config
from src.load.star import TABLE_COLUMNS
from src.quality import checks
from src.quality.runner import QualityRunner

log = logging.getLogger(__name__)

# the tables publish() replaces, in the order they are written
WAREHOUSE_TABLES = list(TABLE_COLUMNS)

# the columns of a quarantined price row that are kept (the staged row has more)
QUARANTINE_COLUMNS = ["run_date", "test_name", "reason", "quarantined_at", "market_id",
                      "market_name", "commodity", "month", "price_lbp", "unit_raw"]


class PublishGuardError(Exception):
    """The new fact table is suspiciously smaller than the stored one: not published."""


def connect(db_path: Path) -> duckdb.DuckDBPyConnection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path))


def table_exists(con, name: str) -> bool:
    return con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
                       [name]).fetchone()[0] > 0


def log_new_members(con, dim: str, natural_id: str, name_col: str) -> None:
    """Logged, not a test (plan, section 6): ids in the new dimension the stored one lacks."""
    if not table_exists(con, dim):
        return  # first publish: everything is new
    new = con.execute(f"""
        SELECT n.{natural_id}, n.{name_col} FROM new_{dim} n
        WHERE n.{natural_id} NOT IN (SELECT {natural_id} FROM {dim})
    """).fetchall()
    for natural, name in new:
        log.warning("publish | new in %s since the last publish: %s (%s)", dim, name, natural)


def check_size_guard(con, new_rows: int) -> None:
    """Step 3: stop if the new fact table lost more than 5% of the stored one's rows."""
    if not table_exists(con, "fact_price"):
        return
    old_rows = con.execute("SELECT count(*) FROM fact_price").fetchone()[0]
    if new_rows < config.PUBLISH_MIN_RATIO * old_rows:
        raise PublishGuardError(f"new fact_price has {new_rows:,} rows, the stored one {old_rows:,}: "
                                f"below {config.PUBLISH_MIN_RATIO:.0%}, not published")
    log.info("publish | size guard ok: %s new rows vs %s stored", f"{new_rows:,}", f"{old_rows:,}")


def publish(db_path: Path, tables: dict[str, pd.DataFrame], runner: QualityRunner) -> None:
    """Replace the warehouse tables with `tables` (name -> DataFrame), all or nothing."""
    missing = set(WAREHOUSE_TABLES) - set(tables)
    if missing:
        raise ValueError(f"publish needs every warehouse table; missing {sorted(missing)}")
    for name in WAREHOUSE_TABLES:  # the schema check: exactly the columns of star.TABLE_COLUMNS
        if list(tables[name].columns) != TABLE_COLUMNS[name]:
            raise ValueError(f"{name} has columns {list(tables[name].columns)}, "
                             f"expected {TABLE_COLUMNS[name]}: not published")

    con = connect(db_path)
    in_transaction = False
    try:
        # 1. register the new tables under the name new_<table>: queryable, not yet stored
        for name in WAREHOUSE_TABLES:
            con.register(f"new_{name}", tables[name])

        # 2. data tests on the new tables (Stop: raise before anything is changed)
        runner.stop_on("T4 fact key unique", checks.t4_fact_key_unique(con, "new_fact_price"))
        runner.stop_on("T5 fact keys in dimensions", checks.t5_fact_keys_in_dims(
            con, "new_fact_price", "new_dim_market", "new_dim_commodity", "new_dim_date"))

        # 3. size guard, 4. what is new
        check_size_guard(con, len(tables["fact_price"]))
        log_new_members(con, "dim_market", "market_id", "market_name")
        log_new_members(con, "dim_commodity", "commodity_id", "commodity_name")

        # 5. replace every table in one transaction
        con.execute("BEGIN TRANSACTION")
        in_transaction = True
        for name in WAREHOUSE_TABLES:
            con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM new_{name}")
        con.execute("COMMIT")
        in_transaction = False
        for name in WAREHOUSE_TABLES:
            n = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
            log.info("publish | %-16s %8s rows", name, f"{n:,}")
    except Exception:
        if in_transaction:
            con.execute("ROLLBACK")
            log.error("publish | failed inside the transaction: rolled back, previous tables kept")
        raise
    finally:
        con.close()


# The operations tables have a fixed schema, written out once here (also the documentation).
OPS_TABLES_DDL = {
    "dq_test_results": """CREATE TABLE IF NOT EXISTS dq_test_results (
        run_date DATE, test VARCHAR, severity VARCHAR, rows_failed BIGINT, status VARCHAR)""",
    "quarantine": """CREATE TABLE IF NOT EXISTS quarantine (
        run_date DATE, test_name VARCHAR, reason VARCHAR, quarantined_at TIMESTAMP,
        market_id VARCHAR, market_name VARCHAR, commodity VARCHAR, month DATE,
        price_lbp DOUBLE, unit_raw VARCHAR)""",
    "run_log": """CREATE TABLE IF NOT EXISTS run_log (
        run_date DATE, started_at TIMESTAMP, finished_at TIMESTAMP, status VARCHAR,
        rows_loaded BIGINT, rows_quarantined BIGINT, rows_out_of_scope BIGINT,
        rows_duplicate BIGINT, error VARCHAR)""",
}


def replace_run_rows(con, table: str, rows: pd.DataFrame, run_date: str) -> None:
    """Delete this run date's rows from `table`, then insert `rows` (idempotent per run date)."""
    con.execute(OPS_TABLES_DDL[table])
    con.execute(f"DELETE FROM {table} WHERE run_date = ?", [pd.Timestamp(run_date).date()])
    if len(rows):
        con.register("incoming", rows)
        con.execute(f"INSERT INTO {table} BY NAME SELECT * FROM incoming")  # columns matched by name
        con.unregister("incoming")


def record_quality(db_path: Path, runner: QualityRunner) -> None:
    """Store dq_test_results and quarantine for runner.run_date (also after a failed run)."""
    run_date = pd.Timestamp(runner.run_date).date()
    results = runner.results_table()
    results["run_date"] = run_date

    quarantine = runner.quarantine_table()
    if len(quarantine):
        quarantine = quarantine[QUARANTINE_COLUMNS].copy()
        quarantine["run_date"] = run_date
        quarantine["quarantined_at"] = pd.to_datetime(quarantine["quarantined_at"])

    con = connect(db_path)
    try:
        con.execute("BEGIN TRANSACTION")
        replace_run_rows(con, "dq_test_results", results, runner.run_date)
        replace_run_rows(con, "quarantine", quarantine, runner.run_date)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    log.info("publish | dq_test_results: %d tests, quarantine: %d rows (run %s)",
             len(results), len(quarantine), runner.run_date)


def record_run(db_path: Path, run: dict) -> None:
    """Append one row to run_log: every run, successful or not, is kept (an audit log, so it
    appends; a re-run of the same date is a new run). `run` has the run_log columns."""
    row = pd.DataFrame([run])
    for col in ["started_at", "finished_at"]:
        row[col] = pd.to_datetime(row[col])
    row["run_date"] = pd.Timestamp(run["run_date"]).date()
    con = connect(db_path)
    try:
        con.execute(OPS_TABLES_DDL["run_log"])
        con.register("incoming", row)
        con.execute("INSERT INTO run_log BY NAME SELECT * FROM incoming")
    finally:
        con.close()
    log.info("publish | run_log: run %s recorded as %s", run["run_date"], run["status"])


def table_checksums(db_path: Path) -> pd.DataFrame:
    """Rows and an order-independent checksum (sum of row hashes) per warehouse table:
    the re-run proof (two publishes of the same input must give identical values)."""
    con = connect(db_path)
    try:
        rows = [(name, *con.execute(f"SELECT count(*), sum(hash(t)) FROM {name} t").fetchone())
                for name in WAREHOUSE_TABLES]
    finally:
        con.close()
    return pd.DataFrame(rows, columns=["table", "rows", "checksum"])
