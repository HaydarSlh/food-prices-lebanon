# Food prices in Lebanese markets: a data pipeline

[![CI](https://github.com/HaydarSlh/food-prices-lebanon/actions/workflows/ci.yml/badge.svg)](https://github.com/HaydarSlh/food-prices-lebanon/actions/workflows/ci.yml)

DSC 620 Data Engineering, course project. Haidar Saleh (202205435), working alone.

**Question.** Since January 2019, how has a monthly food price index (January 2019 = 100)
moved in each Lebanese governorate, compared with the consumer price index and the
market exchange-rate index?

> The pipeline, the dashboard and CI work. Report: `docs/report/report.pdf`; slides: `docs/slides/slides.pdf`.

## Sources

| Source | Type | Licence |
| --- | --- | --- |
| [WFP food prices, Lebanon](https://data.humdata.org/dataset/wfp-food-prices-for-lebanon) | CSV file, found through the HDX catalogue API | CC BY-IGO |
| [World Bank Real Time Prices, Lebanon (currency)](https://data.humdata.org/dataset/lebanon-real-time-prices) | CSV file, found through the HDX catalogue API | CC BY |
| [World Bank Indicators API](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392) | REST API, paginated JSON | CC BY 4.0 |
| [IMF Consumer Price Index](https://data.imf.org/en/datasets/IMF.STA:CPI) (Lebanon's CPI from CAS, monthly) | REST API, SDMX 2.1 XML | IMF terms: reuse with attribution |

## Run it from a fresh clone

Python 3.10 or newer.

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

## Continuous integration

On every push and pull request, GitHub Actions (`.github/workflows/ci.yml`) runs on a fresh
Ubuntu machine with Python 3.11:
1. `pytest -v`;
2. the whole pipeline, without network, on small real samples of the four sources
   (`tests/fixtures/raw/`, described in `tests/fixtures/README.md`);
3. the same pipeline command a second time.

The run log is kept as an artifact of each CI run.
