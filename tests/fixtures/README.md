# CI fixtures: small real samples of the four sources

`raw/` has the same layout as `data/raw/` (`<source>/<run date>/<file>`), so the pipeline reads it
like saved raw files, without network:

```bash
python run_pipeline.py --skip-extract --raw-dir tests/fixtures/raw --db ci.duckdb
```

The CI workflow (`.github/workflows/ci.yml`) runs this command twice on every push.

## What is in the sample

All files come from the real downloads of run date 2026-12-01. They were made by
`python tests/fixtures/make_fixtures.py`, which copies the chosen lines byte for byte.
`.gitattributes` keeps their bytes unchanged in git.

| Source | File(s) | Sample |
| --- | --- | --- |
| WFP food prices, Lebanon | `wfp/2026-12-01/wfp_food_prices_lbn.csv` | 198 rows: markets Akkar and Beirut, July 2018 to December 2020. Food: eggs, sunflower oil and cabbage (130 rows; priced in January 2019, the base month). Not food: the unofficial exchange rate (8 rows, for the Beirut cross-check) and diesel (60 rows, out of scope) |
| World Bank Real Time Prices, Lebanon (currency) | `rtp_fx/2026-12-01/real-time-currency-prices-for-lebanon.csv` | 90 rows: Akkar, Beirut and "Market Average" (out of scope), same months |
| World Bank Indicators API | `worldbank/2026-12-01/*.json` | all six pages, whole (3 indicators × 2 pages) |
| IMF Consumer Price Index API | `imf_cpi/2026-12-01/*.xml` | both answers, whole (all items and food, 2012-01 to 2026-08) |

Expected result of one run: all 8 data-test results pass; row accounting 198 = 130 loaded +
0 quarantined + 68 out of scope + 0 copies; fact_price 130 rows, dim_market 2, dim_commodity 3,
mart_food_index 72 (National, Akkar and Beirut × 24 months), mart_commodity_price 89.

## Sources and licences

| Source | Where | Licence |
| --- | --- | --- |
| WFP food prices for Lebanon | https://data.humdata.org/dataset/wfp-food-prices-for-lebanon | CC BY-IGO |
| World Bank Real Time Prices, Lebanon | https://data.humdata.org/dataset/lebanon-real-time-prices | CC BY |
| World Bank Indicators API | https://datahelpdesk.worldbank.org/knowledgebase/articles/889392 | CC BY 4.0 |
| IMF Consumer Price Index (Lebanon, from CAS) | https://data.imf.org/en/datasets/IMF.STA:CPI | IMF terms: reuse with attribution |
