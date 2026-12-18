# Food prices in Lebanese markets: a data pipeline

[![CI](https://github.com/HaydarSlh/food-prices-lebanon/actions/workflows/ci.yml/badge.svg)](https://github.com/HaydarSlh/food-prices-lebanon/actions/workflows/ci.yml)

DSC 620 Data Engineering, course project. Haidar Saleh (202205435), working alone.

**Question.** Since January 2019, how has a monthly food price index (January 2019 = 100)
moved in each Lebanese governorate, compared with the consumer price index and the
market exchange-rate index?

> The pipeline, the dashboard and CI work. Report: `docs/report/report.pdf`; slides: `docs/slides/food-prices-lebanon.pptx`.

![Dashboard, Answer tab: food price index, CPI and exchange-rate index since January 2019](docs/report/figures/dash_chart1_indices.png)

*The dashboard's Answer tab, National, August 2026: food prices ×63.2 since January 2019, the
dollar ×59.1, consumer prices ×82.2.*

## Sources

| Source | Type | Licence |
| --- | --- | --- |
| [WFP food prices, Lebanon](https://data.humdata.org/dataset/wfp-food-prices-for-lebanon) | CSV file, found through the HDX catalogue API | CC BY-IGO |
| [World Bank Real Time Prices, Lebanon (currency)](https://data.humdata.org/dataset/lebanon-real-time-prices) | CSV file, found through the HDX catalogue API | CC BY |
| [World Bank Indicators API](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392) | REST API, paginated JSON | CC BY 4.0 |
| [IMF Consumer Price Index](https://data.imf.org/en/datasets/IMF.STA:CPI) (Lebanon's CPI from CAS, monthly) | REST API, SDMX 2.1 XML | IMF terms: reuse with attribution |

## Run it from a fresh clone

Python 3.10 to 3.13 (the pinned pandas and DuckDB versions have no ready-made package for 3.14).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env      # macOS/Linux: cp .env.example .env ; then put your email in it
python run_pipeline.py --run-date 2026-12-01                  # the whole pipeline
python run_pipeline.py --run-date 2026-12-01 --skip-extract   # no network: newest saved raw files
pytest -v                                                     # the four unit tests
python -m dashboard.app                                       # dashboard: http://127.0.0.1:8050
```

Raw files land in `data/raw/<source>/<run date>/`, untouched, with one line per file in
`data/raw/manifest.jsonl` (URL, time, size, SHA-256). The warehouse is
`data/warehouse/food_prices.duckdb`. The log of a run is `logs/run_<run date>.log`; its last line
states the outcome, and a failed run exits with code 1. To extract only:
`python -m src.extract.run --run-date 2026-12-01`.

The dashboard reads only the warehouse. Its **Answer** tab has the governorate filter (tiles,
charts 1 and 2) and the commodity filter (chart 3); every chart has a "Table view". Its
**Pipeline** tab shows the last runs, the row accounting, the data tests and the quarantine, and
has a **Run** button (local use only) that starts `run_pipeline.py` and shows its log live.

## The warehouse (star schema)

One DuckDB file. Grain of `fact_price`: **one retail price per market, commodity and month**.

![Star schema: fact_price with dim_date, dim_market and dim_commodity, and the two marts](docs/report/figures/star_schema.png)

## Continuous integration

On every push and pull request, GitHub Actions (`.github/workflows/ci.yml`) runs on a fresh
Ubuntu machine with Python 3.11:
1. `pytest -v`;
2. the whole pipeline, without network, on small real samples of the four sources
   (`tests/fixtures/raw/`, described in `tests/fixtures/README.md`);
3. the same pipeline command a second time;
4. the pipeline on `tests/fixtures/raw_bad/`, the same sample plus 3 made-up bad WFP rows (price 0,
   an unknown unit, a 2031 date), then `tests/fixtures/check_quarantine.py`: all 3 rows must be
   quarantined by data test T2 with their reasons, and the run must still succeed
   (201 = 130 loaded + 3 quarantined + 68 out of scope + 0 copies).

The run log is kept as an artifact of each CI run.
