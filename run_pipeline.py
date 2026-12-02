"""Run the whole pipeline once, for one run date (Week 7).

    python run_pipeline.py --run-date 2026-12-07 [--skip-extract] [--force-download]
                           [--raw-dir DIR] [--db FILE]

extract -> stage -> test (T1 to T3) -> joins and rules -> build the star schema ->
publish (T4, T5, one transaction) -> record the run.

Everything runs inside try/except: on any failure the error is logged, the run is recorded
in run_log as "failed", and the program exits with code 1 (so CI and the Run button see it).
The last line of the log always states the outcome.
"""
import argparse
import logging
from pathlib import Path

from src import config
from src.extract import hdx
from src.extract.run import extract_all, newest_saved
from src.load import star, warehouse
from src.quality import crosschecks
from src.quality.runner import QualityRunner, run_staging_tests
from src.runtime import default_run_date, now_timestamp, setup_logging
from src.transform import joins, rules, staging

log = logging.getLogger("pipeline")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the food-prices pipeline for one run date.")
    parser.add_argument("--run-date", default=default_run_date(), help="YYYY-MM-DD (default: yesterday)")
    parser.add_argument("--skip-extract", action="store_true",
                        help="no network: use the newest raw files already on disk")
    parser.add_argument("--force-download", action="store_true", help="ignore HDX's 'unchanged' check")
    parser.add_argument("--raw-dir", default=str(config.RAW_DIR), help="folder of the raw files")
    parser.add_argument("--db", default=str(config.DB_PATH), help="DuckDB warehouse file")
    return parser.parse_args()


def extract_step(args: argparse.Namespace) -> dict:
    """The four sources, downloaded now or (with --skip-extract) taken from disk."""
    if args.skip_extract:
        return newest_saved(Path(args.raw_dir))
    return extract_all(args.run_date, Path(args.raw_dir), args.force_download)


def stage_step(extracted: dict) -> dict:
    """Each source cleaned on its own (section 5.1)."""
    return {
        "wfp": staging.stg_wfp_prices(extracted["wfp"].paths[0], staging.load_units()),
        "rtp_fx": staging.stg_market_fx(extracted["rtp_fx"].paths[0]),
        "worldbank": staging.stg_wb_indicators(extracted["worldbank"].paths),
        "imf_cpi": staging.stg_imf_cpi(extracted["imf_cpi"].paths),
    }


def build_step(staged: dict, runner: QualityRunner, run_date: str) -> tuple[dict, dict]:
    """Tests T1 to T3, joins, business rules, cross-checks and the star schema.
    Returns (the warehouse tables, the row counts for run_log)."""
    prices = run_staging_tests(staged, runner)                    # T1, T2 (quarantine), T3

    cpi = joins.monthly_cpi(staged["imf_cpi"].table)
    priced, _ = joins.j1_market_fx(prices, staged["rtp_fx"].table)
    priced, _ = joins.j2_cpi(priced, cpi)
    priced = rules.apply_price_rules(priced, cpi)                 # BR1 to BR3

    crosschecks.fx_rtp_vs_wfp(staged["wfp"].side["wfp_fx"], staged["rtp_fx"].table)
    crosschecks.inflation_imf_vs_worldbank(staged["imf_cpi"].table, staged["worldbank"].table)

    dim_market = star.build_dim_market(priced)
    dim_commodity = star.build_dim_commodity(priced)
    tables = {
        "dim_date": star.build_dim_date(rules.br4_cpi_indices(staged["imf_cpi"].table),
                                        rules.br4_fx_index(staged["rtp_fx"].table),
                                        staged["worldbank"].table, priced["month"].max()),
        "dim_market": dim_market,
        "dim_commodity": dim_commodity,
        "fact_price": star.build_fact_price(priced, dim_market, dim_commodity, run_date),
        "mart_food_index": star.build_mart_food_index(rules.br4_food_index_mart(priced)),
        "mart_commodity_price": star.build_mart_commodity_price(rules.br5_commodity_price(priced)),
    }

    # row accounting (section 5.1): every raw WFP row is loaded, quarantined, out of scope or a copy
    wfp = staged["wfp"]
    counts = {
        "rows_loaded": len(tables["fact_price"]),
        "rows_quarantined": len(wfp.table) - len(prices),
        "rows_out_of_scope": wfp.rows_out_of_scope,
        "rows_duplicate": wfp.rows_duplicate,
    }
    assert wfp.rows_parsed == sum(counts.values()), f"row accounting does not add up: {counts}"
    log.info("row accounting | raw %d = loaded %d + quarantined %d + out of scope %d + copies %d",
             wfp.rows_parsed, counts["rows_loaded"], counts["rows_quarantined"],
             counts["rows_out_of_scope"], counts["rows_duplicate"])
    return tables, counts


def save_hdx_state(extracted: dict) -> None:
    """D5: remember HDX's last_modified, only now that the publish succeeded."""
    for source in ["wfp", "rtp_fx"]:
        if extracted[source].state:
            hdx.save_state(source, extracted[source].state)


def main() -> None:
    args = parse_args()
    log_file = setup_logging(config.LOG_DIR, args.run_date)          # logs/run_<run date>.log
    started_at = now_timestamp()
    runner = QualityRunner(args.run_date, checked_at=started_at)
    counts = {"rows_loaded": None, "rows_quarantined": None, "rows_out_of_scope": None, "rows_duplicate": None}
    log.info("pipeline start | run date %s | raw %s | db %s | skip extract %s | log %s",
             args.run_date, args.raw_dir, args.db, args.skip_extract, log_file)

    try:
        extracted = extract_step(args)
        staged = stage_step(extracted)
        tables, counts = build_step(staged, runner, args.run_date)
        warehouse.publish(Path(args.db), tables, runner)              # T4, T5, one transaction
        save_hdx_state(extracted)
        status, error = "success", None
    except Exception as exc:
        status, error = "failed", f"{type(exc).__name__}: {exc}"
        log.exception("pipeline step failed: %s", error)

    # the records are written in both cases, so a failed run is visible on the Pipeline tab
    try:
        if runner.results:                                            # some tests ran
            warehouse.record_quality(Path(args.db), runner)
        warehouse.record_run(Path(args.db), {"run_date": args.run_date, "started_at": started_at,
                                             "finished_at": now_timestamp(), "status": status,
                                             **counts, "error": error})
    except Exception as exc:
        status = "failed"
        error = error or f"could not record the run: {type(exc).__name__}: {exc}"
        log.exception("could not record the run: %s: %s", type(exc).__name__, exc)

    if status != "success":
        log.error("pipeline FAILED | run date %s | %s", args.run_date, error)
        raise SystemExit(1)
    log.info("pipeline SUCCESS | run date %s | %s rows loaded, %s quarantined",
             args.run_date, f"{counts['rows_loaded']:,}", f"{counts['rows_quarantined']:,}")


if __name__ == "__main__":
    main()
