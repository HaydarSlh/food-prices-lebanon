# Implementation plan (working copy, 2 December 2026)

DSC 620 Data Engineering, course project. Haidar Saleh, working alone.
Due **Tuesday 8 December 2026, 9:00 AM** (GitHub repository, report PDF, slides PDF on Blackboard).
Presentations 8 to 11 December: 10 minutes + 5 minutes of questions, with a live run.

This file is the single source of truth for building the project. Every decision in it is
settled with the student; do not change one without asking. The longer discussion record
(options compared, reasons) is in the shared plan document; section 3.4 of this file
repeats the one decision that must appear in the report and slides.

---

## 0. Status

**Done**
- Proposal validated by the instructor (topic T1, alone).
- All decisions settled (section 2).
- Profiling of WFP and RTP done (section 4); results drive the staging rules.
- Extraction layer written and run for real: `src/config.py`, `src/runtime.py`,
  `src/extract/{common,hdx,wfp_prices,rtp_fx,worldbank,imf_cpi,run}.py`.
  Command: `python -m src.extract.run --run-date YYYY-MM-DD`.
- Staging and the quality runner with T1 to T3 built and passing on the real files for WFP,
  RTP and the World Bank.
- **2 Dec: CAS dropped (decision D1b, section 2).** Its workbook holds only the latest month and
  its archive has PDFs to 2013, so it cannot give a monthly CPI from 2019. The CPI now comes
  from the **IMF CPI API**, which republishes CAS's index monthly.
- 2 Dec: IMF test request works **without a key** (HTTP 200, SDMX 2.1 XML). Food code `CP01`
  confirmed. `src/extract/imf_cpi.py` and `stg_imf_cpi` written; T1 covers it (observations
  counted on the raw text vs parsed rows). Real run 2026-12-01: 176 months per series,
  2012-01 to 2026-08, no gaps, no nulls; all six T1 to T3 checks pass.
- 2 Dec: CAS removed: `cas_cpi.py`, its `EXTRACTORS` entry, the `CAS_*` settings,
  `beautifulsoup4`; README source row now names the IMF. The CAS raw file stays under `data/`.
  `openpyxl` removed too (only the CAS workbook needed it).
- 2 Dec: IMF fallback (D9, step 1e) in `imf_cpi.extract`, tested offline with a failing session.
- 2 Dec: joins J1 and J2 (`src/transform/joins.py`) and rules BR1 to BR3
  (`src/transform/rules.py`, documented in `docs/business_rules.md`). Run 2026-12-01:
  34,134 rows in and out of both joins, 0 unmatched, 0 NULL results. Checked: hand
  recomputation of each rule; real = nominal in January 2019; May 2022 official/market dollar
  ratio 19.2 (matches profiling); anti-join report, `many_to_one` guard and missing-base-month
  guard with broken inputs.
- 2 Dec: BR2 also gives `usd_official_per_unit` (decided 2 Dec: chart 3 compares it with
  `usd_market`; `usd_official` kept per pack for traceability). Added to `fact_price` (section 7).
- 2 Dec: **BR4** in `src/transform/rules.py`: CPI and food CPI indices, exchange-rate index
  (national rate = median of the 27 RTP markets, identical in practice) and the chained food
  index (`chained_index`, `br4_food_index_mart`: 270 series = 9 scopes × 30 commodity choices,
  92 months, 7 s). Checked on hand-made cases (plan's example 100 → 104.9 → 115.4 → 113.1,
  commodity appearing/disappearing, gap month, geometric means, no base price, symmetry).
  August 2026, January 2019 = 100: food index National 6,323 (× 63), CPI × 82, food CPI × 328,
  exchange rate × 59; governorates from 5,142 (Akkar) to 7,300 (Beirut). No NULL month in any
  governorate's "All food" index. **180 of 270 series are all NULL**: single commodities with no
  January 2019 price (19 of 29, incl. bread, rice, sugar, flour). Resolved by D13 (option D): the
  mart keeps only "All food", 9 scopes × 92 months, none NULL.
- 2 Dec: logged cross-checks (`src/quality/crosschecks.py`): RTP vs WFP Beirut rate, largest gap
  2.83% over 76 months (warn above 10%); IMF yearly-average inflation vs World Bank, 2013 to 2025,
  identical to 0.00 points (warn above 0.5). Warnings checked with broken inputs.
- 2 Dec: git: one branch per step, PR to `main` (HaydarSlh/food-prices-lebanon).
- 2 Dec: PR #1 (step 2) merged. Section 4.1: the three checks on the food index vs food CPI gap.
- 2 Dec: **warehouse** (step 3, branch `warehouse-star-schema`): star schema, `mart_food_index`,
  idempotent publish, T4 and T5 (section 7, "Implementation"). Run 2026-12-01 into a scratch
  database: dim_date 176, dim_market 27, dim_commodity 29, fact_price 34,134, mart_food_index 828
  rows; all 8 test results pass; publishing twice gives identical counts and checksums. Checked
  to stop with the stored tables unchanged: T4 (duplicate key), T5 (orphan key), size guard
  (half the rows), schema check (extra column), and a database error injected inside the
  transaction (rolled back). The real warehouse file is written by `run_pipeline.py` (step 4).
- 2 Dec: **BR5 and `mart_commodity_price`** (approved): per commodity and month, the median over
  markets of `usd_market` and `usd_official_per_unit`, and `n_markets`; 2,279 rows; identical on
  re-publish. Finding: the median does not absorb a jump shared by most markets (tomato paste
  April 2021: 21 of 22 markets ~10×; see section 4, WFP).
- 2 Dec: PR #2 (step 3) merged.
- 2 Dec: **step 4** (branch `pipeline-runner-and-unit-tests`): `run_pipeline.py` (extract → stage →
  T1-T3 → joins, BR1-BR5, cross-checks → star schema → publish with T4, T5 → `record_quality`,
  `record_run`), `run_log`, `--skip-extract`; `pytest.ini` and `tests/test_units.py` (U1 to U4).
  Real runs, run date 2026-12-01, into `data/warehouse/food_prices.duckdb`: A with extraction
  (50 s), B with extraction (11 s: HDX unchanged, WFP and RTP reused, D5), C with
  `--skip-extract` (2 s): identical counts and checksums for all six tables. Row accounting
  40,702 = 34,134 + 0 + 6,568 + 0. Failing runs (scratch database): no saved files → failed,
  exit 1; a missing World Bank page → T1 fails, recorded in `dq_test_results`, exit 1; no
  warehouse table written, HDX state untouched. `pytest -v`: 4 passed in 1.6 s; U1 and U4 shown
  to fail on the bugs they guard against (line 2 dropped; publish appending).
- 2 Dec: PR #3 (step 4) merged.
- 2 Dec: **step 5** (branch `dashboard-answer-and-pipeline-tabs`): the Dash app, `python -m dashboard.app`
  (http://127.0.0.1:8050). Files: `dashboard/app.py` (layout, callbacks), `data.py` (every query,
  short read-only connections, 3 tries if the file is locked), `figures.py` (charts, tables, tiles),
  `run_button.py` (Popen, lock file), `assets/style.css`, `assets/architecture.svg`.
  Answer tab: "data as of" line, 2 KPI tiles, charts 1 to 3, each chart with a "Table view".
  Chart 2 also shows "National" as a bar, so the selected scope is always highlighted. A commodity
  with no price since January 2019 (Spinach, last price December 2016) shows a message instead of
  an empty chart. Display arithmetic only in the queries (index / 100 for "×N", index - 100 for
  "% since January 2019", the ratio of two months for the change in one month).
  Pipeline tab: Run button, architecture diagram, last runs, row accounting bars, the tests of
  the latest run, the quarantine. Colours from the dataviz reference palette (slots 1 to 3,
  validated for colour-blind readers); light mode only.
  Checked in the browser: Run with saved files, run date 2026-12-01: log shown live, button
  disabled, lock file created then removed, "success", both tabs reloaded (5th run_log row).
  A failing run (scratch run date 2026-11-30, warehouse held open by another process): red
  message, exit code 1, the log's traceback shown, button enabled again, lock removed. Lock already
  present and a bad date: refused with a message.
  Finding: DuckDB lets only one process open the file for writing, and a read-only reader also
  blocks a writer. The dashboard's connections last milliseconds, but `warehouse.connect` in the
  pipeline does not retry, so a click exactly during a publish could fail that run (it is then
  recorded as failed and can be run again).
- 2 Dec: PR #4 (step 5) merged.
- 2 Dec: **step 6** (branch `ci-fixtures-and-fresh-clone`): `.github/workflows/ci.yml` (section 11:
  Ubuntu, Python 3.11, `pytest -v`, then the fixture run twice; the log kept as an artifact).
  Fixtures in `tests/fixtures/raw/`, made by `tests/fixtures/make_fixtures.py` from the real files of
  2026-12-01 (lines copied byte for byte; `.gitattributes` keeps the bytes). WFP 198 rows (Akkar and
  Beirut, 2018-07 to 2020-12, eggs, sunflower oil, cabbage, the unofficial exchange rate, diesel),
  RTP 90 rows, all World Bank pages and both IMF answers; sources and licences in
  `tests/fixtures/README.md`. Local fixture run, twice: all 8 test results pass, 198 = 130 + 0 + 68
  + 0, J1 and J2 match 130 of 130. README: CI badge and section.
  **First CI run on GitHub: green** (run 46973628737, 38 s; Python 3.11: every step passed, so the
  code also runs on 3.11). Note from GitHub: the actions' Node.js 20 is deprecated (they run on
  Node.js 24 instead; no action needed now).
- 2 Dec: PR #5 (step 6) merged.
- 3 Dec: **step 7, drafts** (branch `report-slides-and-rehearsal`). Report `docs/report/report.docx`
  and `.pdf` (6 pages, 9 figures, sections of plan 12), slides `docs/slides/slides.pptx` and `.pdf`
  (12 slides, speaker notes with the timing of the 10-minute talk), `docs/rehearsal.md` (setup, demo
  steps, fallbacks, expected questions, submission checklist). Made by `tools/make_figures.py`
  (coverage chart, CI run image), `tools/make_report.py`, `tools/make_slides.py`,
  `tools/export_pdf.ps1` (Word and PowerPoint export the PDFs); libraries in
  `tools/requirements.txt` (not the pipeline's). Dashboard screenshots in `docs/report/figures/`.
  From now on the .docx and .pptx are edited by hand; the scripts made the first drafts.
  **Still to do (Haidar):** read both; rehearse twice with the live run; tag `v1.0`; upload the PDFs.
  **Fresh-clone test** (clone from GitHub into an empty folder, new venv, `pip install -r
  requirements.txt`, `.env` from `.env.example`): `pytest` 4 passed; fixture run success; full run
  with extraction, run date 2026-12-01, 38 s, success, and the six tables have **the same counts and
  checksums as the main warehouse**; the dashboard starts and shows the same numbers, no browser
  console error.
- 6 Dec: **review fixes** (same branch, from a second reviewer's list):
  - Quarantine shown in CI: `tests/fixtures/raw_bad/` = the fixtures plus 3 made-up WFP rows (price
    0, unit `2 BOXES`, a 2031 date; made by `make_fixtures.py`, documented as not real in
    `tests/fixtures/README.md`). New CI steps: the pipeline on `raw_bad`, then
    `tests/fixtures/check_quarantine.py` (not collected by pytest, so still 4 unit tests). Local run:
    success, 201 = 130 + 3 + 68 + 0, the 3 reasons in `quarantine`.
  - Star schema diagram `docs/report/figures/star_schema.png` (`tools/make_figures.py
    --star-only`, columns from `TABLE_COLUMNS`): report section 6 (Figure 4), a new slide, README.
  - Tile 2 showed "-0.0%": `signed_pct()` in `dashboard/app.py` writes "0.0%"; tiles screenshot
    re-taken.
  - Architecture slide split in two larger halves; slides re-timed (14 slides; architecture, star
    schema and quality from 1:30 to 4:00, the rest unchanged); `docs/rehearsal.md` updated, with
    the extra oral questions (chained_index, stop_on vs quarantine, Run button, IMF = World Bank).
  - Report: red placeholders removed (8 Dec: Haidar had the IMF approval sentence in section 2
    removed). Section 10, AI disclosure,
    rewritten in Haidar's words with where the agent was used and what he changed. 7 pages, 10
    figures. README: a dashboard screenshot.
- 8 Dec: PR #6 merged. **Report checked against the course's required structure** (branch
  `report-requirements-gaps`): section 2's table now has type and access, volume, update frequency
  (HDX's own `data_update_frequency`: WFP 30 days, RTP 14 days; World Bank yearly, IMF monthly
  values) and terms; section 3 names the raw, staging and warehouse layers; section 6 says why this
  grain; section 9 is "Limitations and next steps"; section 10 is "Contributions and AI disclosure".
  8 pages.
- 8 Dec: PR #7 merged; CI green on `main` (commit `2168d94`). Repository made **public**. **`v1.0`
  tagged** on `2168d94` and pushed (later commits, such as this status, are not graded).
- 8 Dec: **demo rehearsal** as in `docs/rehearsal.md`: no lock file left; `pytest -v` 4 passed;
  dashboard started; Pipeline tab, run date 2026-12-07 (yesterday), "use saved raw files" ticked,
  **Run**: the log streamed live, the button was disabled during the run, success in 4 s; a new
  `run_log` row (34,134 loaded, 0 quarantined, 6,568 out of scope, 0 copies); 8 tests pass; no
  browser console error. Answer tab after the run: "Data as of ... 07 December 2026", the same
  numbers (National ×63.2, dollar ×59.1, CPI ×82.2, tile 2 "0.0%"); governorate filter set to Beirut:
  ×73.0. No lock file left after stopping the dashboard. (The warehouse now holds run 2026-12-07,
  made from the same raw files as 2026-12-01: the numbers are the same.)
- 18 Dec: **report redesigned** (branch `report-design`; after the graded `v1.0`, the tag is not
  moved). Same content and numbers, new look: green cover whose bars are the real national food
  index, summary and contents page, numbered sections and subsections, green table headers with
  captions, amber note boxes, running header and footer. The look is in `tools/report_style.py`, the
  words in `tools/make_report.py`; report-coloured figures with `tools/make_figures.py
  --report-only`; `tools/export_pdf.ps1` fills in the contents page. 11 pages: cover, summary and
  contents, and 9 pages of report (section 12 planned 6 to 8).
- 18 Dec: PR #9 merged. **Last check of the repository** (branch `final-repo-fixes`): the full run twice
  into a scratch database gives the same counts and checksums as the main warehouse. Fixed: paths to the
  old slides file; README's Python versions (3.10 to 3.13: pandas 2.2.3 does not install on 3.14); numpy
  named in `requirements.txt`; GitHub actions that no longer use Node.js 20; the empty `src/profile/`
  removed. Slides: the three fonts saved inside the .pptx, RTP's update frequency corrected (every 14
  days, not weekly), text overlaps on slides 3 and 13 fixed, PDF added. The student ID removed from
  the files (public repository). `v1.0` moved to the merge of this branch, at Haidar's request.
- 18 Dec: Haidar confirmed that the instructor approved the IMF API as the CPI source (D1b).

**Next, in order**
1. **CPI source switch** (section 3, "CPI source change"):
   a. (done) The instructor approved the IMF API (the email is in section 3).
   b. ~~Test one request to the IMF API~~ (done: no key needed).
   c. (done) Write `src/extract/imf_cpi.py` (overall CPI `_T` and food CPI `CP01`, monthly index) and
      `stg_imf_cpi`; add T1 for it; add it to `EXTRACTORS` in `src/extract/run.py`.
   d. (done) Remove CAS: delete `src/extract/cas_cpi.py`, its entry in `EXTRACTORS`, the `CAS_*`
      settings in `src/config.py`, any CAS staging code, and `beautifulsoup4` from
      `requirements.txt` if nothing else uses it. Keep the raw CAS file already downloaded
      out of git (it is under `data/`).
   e. (done) Fallback if the IMF API fails on a run (D9): reuse the newest saved IMF answer with a
      WARNING, else stop. In `imf_cpi.extract`; tested offline with a failing session.
2. ~~Joins, business rules BR1 to BR4, chained food index, cross-checks~~ (done, branch
   `business-rules-and-food-index`, PR #1 to `main`), including D13 (option D).
3. ~~Warehouse: star schema, `mart_food_index`, idempotent publish, T4 and T5~~ (done, branch
   `warehouse-star-schema`, PR #2), with `mart_commodity_price` (BR5) for chart 3.
4. ~~`run_pipeline.py` with `run_log`; unit tests U1 to U4~~ (done, branch `pipeline-runner-and-unit-tests`).
5. ~~Dash app: Answer tab and Pipeline tab with the Run button (section 9)~~ (done, branch
   `dashboard-answer-and-pipeline-tabs`).
6. ~~CI with fixtures (section 11). README. Fresh-clone test.~~ (done, branch `ci-fixtures-and-fresh-clone`)
7. ~~Report, slides, rehearsal (section 12)~~ (done, branches `report-slides-and-rehearsal` and
   `report-requirements-gaps`; `v1.0` tagged 8 Dec). **Still to do (Haidar):** upload to Blackboard
   (repository link, `report.pdf`, `slides.pdf`) before 9:00 AM; rehearse the talk once more.

**Schedule from today** (not binding since 2 Dec: work goes step by step, one branch and one PR to
`main` per step; only the deadline holds)

| Day | Work |
| --- | --- |
| Wed 2 Dec | Real extraction run; staging; quality runner T1 to T3 (done); CPI switch to the IMF API; joins J1 and J2 |
| Thu 3 Dec | Business rules incl. chained index; warehouse + publish + T4, T5; `run_pipeline.py`; U1 to U4; pipeline runs end to end, twice |
| Fri 4 Dec | Dash app, both tabs, Run button |
| Sat 5 Dec | CI workflow + fixtures; README; fresh-clone test |
| Sun 6 Dec | Report (6 to 8 pages) |
| Mon 7 Dec | Slides; rehearse twice with the live run; tag `v1.0`; PDFs |
| Tue 8 Dec | Submit before 9:00 AM |

If time runs short, drop in this order: the Run button, chart 3, the KPI tiles. Never drop a required item.

---

## 1. Question

**Since January 2019, how has a monthly food price index (January 2019 = 100) moved in each
Lebanese governorate, compared with the consumer price index and the market exchange-rate index?**

Audience: a WFP or NGO food-security analyst setting a cash-transfer value. The analysis is
**descriptive** (the instructor's instruction): it compares three indices side by side and never
claims one causes another.

---

## 2. Settled decisions

| # | Decision |
| --- | --- |
| D1 | Four sources. ~~CAS monthly CPI~~ (approved 30 Nov, dropped 2 Dec: see D1b) |
| D1b | **2 Dec: the monthly CPI comes from the IMF CPI API** (CAS's index, republished monthly); CAS is removed from the pipeline (option B; options A and C in section 3) |
| D2, D10 | Bonus extension: **CI** (GitHub Actions on every push) |
| D3 | Food index: **chained** geometric-mean index, January 2019 = 100 (section 3.4) |
| D4 | Warehouse: **DuckDB**, one file `data/warehouse/food_prices.duckdb` |
| D5 | HDX files: reuse the saved file when HDX `last_modified` is unchanged (implemented) |
| D6 | Monthly national context (CPI indices, exchange-rate index, official rate) lives on `dim_date` |
| D7 | Dashboard: 3 charts, 2 filters |
| D8 | Keep all months from 2012 in the warehouse; the dashboard starts at January 2019 |
| D9 | Fallback (changed 2 Dec): if the IMF request fails, reuse the newest saved IMF raw answer (an earlier run date, both series present and readable) with a WARNING; if none exists, stop the run. The World Bank yearly CPI is no longer a fallback, only the yearly cross-check |
| D11 | Chart 1 uses a linear axis from 0 (Week 7 rule) |
| D12 | Two KPI tiles at the top of the Answer tab |
| D13 | 2 Dec, option D: `mart_food_index` keeps only the "All food" index (8 governorates + National). The governorate filter drives chart 1, chart 2 and the KPI tiles; the commodity filter drives chart 3 only (prices per standard unit, all 29 food commodities). No single-commodity index: 19 of 29 commodities have no January 2019 price |
| Tests | Exactly **5 data tests** (T1 to T5) and **4 unit tests** (U1 to U4) |
| UI | Dash app with two tabs: Answer and Pipeline; the Pipeline tab has a Run button |

---

## 3. Sources

| Source | Type | What we take | Licence |
| --- | --- | --- | --- |
| WFP food prices, Lebanon (HDX dataset `wfp-food-prices-for-lebanon`) | CSV file via HDX catalogue API | 40,702 monthly retail prices, 2012-08 to 2026-08, 27 markets, 8 governorates | CC BY-IGO |
| World Bank Real Time Prices, Lebanon (HDX `lebanon-real-time-prices`, resource "Real Time Currency Prices for Lebanon") | CSV file via HDX catalogue API | Monthly market (unofficial) LBP/USD rate, 27 markets, 2012-01 to 2026-08 | CC BY |
| World Bank Indicators API | REST API, paginated JSON | `FP.CPI.TOTL` (CPI level), `FP.CPI.TOTL.ZG` (inflation %), `PA.NUS.FCRF` (official rate), 2000 to 2025 | CC BY 4.0 |
| IMF Consumer Price Index (dataflow `IMF.STA,CPI`) | REST API (SDMX 2.1) | Lebanon's monthly CPI index (December 2013 = 100), overall (`LBN.CPI._T.IX.M`) and food (`LBN.CPI.CP01.IX.M`), from CAS, 2012-01 to 2026-08 (176 months; 2019-01 = 107.2, 2026-08 = 8,816.4) | IMF terms: reuse permitted with attribution. Approved by the instructor (not on the sheet's list) |

### CPI source change (2 December)

**Why:** `10-CPI_October2026.xlsx` holds only October 2026, September 2026 and October 2025; the
CPI page links no other workbook; the archive has PDFs for 1998 to 2013 only. CAS cannot give a
monthly CPI from January 2019, which BR3, BR4 and chart 1 need.

**Options compared:** A. IMF API for the CPI, CAS kept as a cross-check of the latest month;
**B. IMF API for the CPI, CAS dropped (chosen)**; C. World Bank yearly CPI only (not kept; D9 now reuses the last saved IMF answer).

**IMF API:** base `https://api.imf.org/external/sdmx/2.1/data/IMF.STA,CPI/{key}`, keys
`LBN.CPI._T.IX.M` (all items, index) and the food key with `CP01` in place of `_T` (confirm the
exact food code with a first request or the dataflow structure). Same rules as every extractor:
timeout, retries on 429 and 5xx, honest User-Agent, raw response saved untouched, manifest line,
count check (T1). A response with no series must raise, not return an empty table.

**Email to the instructor (approved):**
> Dear Dr. Audi, the CAS workbook only contains the latest month, and its archive has PDFs only up
> to 2013, so it cannot give a monthly CPI from 2019. The IMF publishes the same CAS consumer price
> index (overall and food) monthly since 2019 through its free SDMX API, reusable with attribution.
> May I use the IMF API for the monthly CPI? Best regards, Haidar Saleh

**For the report:** one paragraph in *Sources*: CAS was the planned source; profiling showed it
publishes only the latest month; the IMF republishes CAS's index monthly, so the numbers are still
CAS's own. This is a data problem found and fixed, worth a sentence in the talk.

### 3.4 Decision record: why a chained food index (must appear in the report and slides)

**Problem (from profiling):** only 10 food commodities have a January 2019 price; bread, rice,
sugar and flour start in March 2021; from June 2023 WFP publishes one series per governorate and
only cabbage, eggs and oil of the 2019 commodities continue. A fixed January 2019 basket would be
empty from June 2023 and could never include bread.

**Options compared:** A chained index (chosen); B fixed basket of the 3 commodities that last;
C fixed basket of the 11 staples with base March 2021 (loses 2019 to 2021, changes the question).

**Why A works:** only month-to-month changes of the *same commodity in the same market* enter the
chain, never price levels, so a commodity appearing or disappearing causes no jump. The June 2023
switch causes no break: all 152 June 2023 prices have a May 2023 price in the same market.
The geometric mean treats rises and falls symmetrically.

**Limits to state:** the basket changes over time; no weights; chained indices can drift slightly.

**Slide:** a coverage chart (commodities reported per month), the three options, and the worked
example 100 → 104.9 → 115.4 → 113.1.

---

## 4. Profiling results (drive the staging rules)

**WFP**
- 40,702 rows. No `#` tag row: line 2 is a real price (Akkar, August 2012).
- Columns: `date, admin1, admin2, market, market_id, latitude, longitude, category, commodity,
  commodity_id, unit, priceflag, pricetype, currency, price, usdprice`.
- All `pricetype` = Retail, all `currency` = LBP. No duplicate (market_id, commodity_id, date).
  No missing or zero prices. Every date is the 15th of the month.
- Every commodity has exactly one unit (for example bread 800 G).
- Non-food (`category == "non-food"`): 3 fuels and "Exchange rate (unofficial)" (Beirut, 76 rows
  from 2020-05; these are the only `priceflag == "aggregate"` rows).
- `price / usdprice` ≈ 1,505 in every year 2012 to 2022, 14,999 in 2023, ≈ 89,500 after:
  WFP's dollar prices use the official rate. In May 2022 they were about 19 times too high.
- Month-on-month jumps above 5× shared by most markets of a commodity (2 Dec): tomato paste
  April 2021 (21 of 22 markets ~10× March and May), sugar April 2021 (23 of 24), canned sardines
  August 2021 (23 of 23); October 2022 lettuce (25 of 26), cabbage (18 of 26), cucumbers (16 of
  26). Likely errors at the source for the first three (they reverse the next month). Rows kept and
  flagged `is_outlier`; the median of BR5 cannot remove them; they show in chart 3 and briefly in
  the chained index (the jump and its reversal cancel out).
- Coverage: 10 food commodities in January 2019; staples from 2021-03; from 2023-06, 8 series
  whose market names equal the governorate names (Akkar, Bekaa, North, South, Mount Lebanon,
  El Nabatieh, Baalbek-El Hermel, Beirut).

**RTP exchange rates**
- 4,928 rows, 2012-01-01 to 2026-08-01 (first of each month). No tag row.
- Useful columns: `mkt_name`, `adm1_name`, `DATES`, `c_exchange_rate_unofficial` (close).
  `exchange_rate_unofficial` equals the close. Most other columns are empty for Lebanon.
- 28 markets: WFP's 27 with **identical names**, plus "Market Average" (out of scope).
- The rate is identical across the 27 markets every month: in practice one national market rate.
- Beirut's rate is within ±3% of WFP's own unofficial rate over 76 months.

**CAS (dropped 2 Dec):** the workbook holds only the latest two months and the same month a year
earlier; no history. See section 3, "CPI source change".

**IMF CPI** (2 Dec): no key needed; XML, one `Series` with one `Obs` per month
(`TIME_PERIOD="2019-M01"`, `OBS_VALUE`). Requested from 2012-01 (`config.IMF_START_PERIOD`) so every
WFP price month has a CPI (D8, BR3): 176 months to 2026-08 for both series, no gaps, no nulls.
Food CPI 2019-01 = 113.3, 2026-08 = 37,122.0.

**World Bank** (2 Dec): 26 records per indicator (2000 to 2025). Nulls: CPI level 2000 to 2007,
inflation 2000 to 2008 (kept as NULL, logged); official rate has none (1,507.5 to 2022,
13,875.6 in 2023, 89,500 after).

### 4.1 Food index ×63 vs CAS food CPI ×328: three checks (2 Dec, run of 2026-12-01)

August 2026, January 2019 = 100: WFP chained food index (National, all food) 6,323 (×63.2);
CAS food CPI 32,776 (×327.8); CAS CPI all items 8,222 (×82.2); market dollar 5,908 (×59.1).
**Conclusion (descriptive):** the gap is between the two sources, not in our method. Direct
price ratios with no chaining sit near our index (×49 to ×97), far from ×328. Our chain drifts
downward somewhat (cabbage most), a limitation for the report.

**Check 1: direct ratios, August 2026 / January 2019, LBP per standard unit** (national medians;
"same markets" = markets priced in both months)

| Commodity | Jan 2019 | Aug 2026 | Direct | Same markets (n) | Chained (same commodity) | Chained / direct | Direct in US$ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Cabbage (kg) | 750 | 37,074 | ×49.4 | ×50.2 (3) | ×23.9 | 0.48 | ×0.84 |
| Eggs (each) | 180 | 11,602 | ×64.5 | ×63.5 (7) | ×65.5 | 1.02 | ×1.09 |
| Oil, sunflower (L) | 2,098 | 202,467 | ×96.5 | ×96.5 (6) | ×78.0 | 0.81 | ×1.63 |

- Geometric mean of the three direct ratios: ×67.5; of the three chained: ×50 (about 26% lower).
- Same-market ratios equal the national-median ratios: the June 2023 switch to one series per
  governorate does not distort them.
- **For the limitations section:** the chain halves cabbage (volatile, seasonal), trims oil by 19%,
  leaves eggs unchanged. Chained indices without weights drift; here the drift is downward.

**Check 2: year by year, December (2026: August), January 2019 = 100**

| | Food index (WFP) | Food CPI (CAS) | CPI all (CAS) | Dollar (RTP) |
| --- | --- | --- | --- | --- |
| 2019 | 109 | 108 | 108 | 136 |
| 2020 | 253 | 541 | 265 | 546 |
| 2021 | 1,015 | 2,916 | 859 | 1,716 |
| 2022 | 2,197 | 7,084 | 1,908 | 2,864 |
| 2023 | 5,234 | 21,789 | 5,575 | 5,921 |
| 2024 | 5,723 | 26,618 | 6,585 | 5,908 |
| 2025 | 6,012 | 30,515 | 7,390 | 5,908 |
| 2026-08 | 6,323 | 32,776 | 8,222 | 5,908 |

Change within each year (× on the previous year-end): 2020 food index ×2.31, food CPI ×5.02,
dollar ×4.02; 2021 ×4.01, ×5.39, ×3.14; 2023 ×2.38, ×3.08, ×2.07; 2024 to 2026 the dollar is flat
while the food CPI still rises ×1.22, ×1.15, ×1.07 (food index ×1.09, ×1.05, ×1.05). The gap opens
in 2020 to 2021 and keeps widening after 2023.

**Check 3: index ÷ dollar index (prices in US$ terms, January 2019 = 1.00)** (for the results section)

| | Food index ÷ dollar | Food CPI ÷ dollar | CPI all ÷ dollar |
| --- | --- | --- | --- |
| 2019 | 0.81 | 0.79 | 0.79 |
| 2020 | 0.46 | 0.99 | 0.48 |
| 2021 | 0.59 | 1.70 | 0.50 |
| 2022 | 0.77 | 2.47 | 0.67 |
| 2023 | 0.88 | 3.68 | 0.94 |
| 2024 | 0.97 | 4.51 | 1.11 |
| 2025 | 1.02 | 5.17 | 1.25 |
| 2026-08 | 1.07 | 5.55 | 1.39 |

WFP food prices in dollars fell to about half in 2020 (prices lagged the collapsing lira) and are
back near their January 2019 level (×1.07); CAS's food CPI in dollars is ×5.55. Possible reasons to
state without claiming a cause: different baskets (29 WFP staples, mostly imported or packaged,
in WFP's markets, vs CAS's weighted national food basket) and different methods.

---

## 5. Transform

### 5.1 Staging (Week 5, six steps in order: rename, cast, standardize, placeholders → NULL, one row per key, flag)

Each staging function lives in `src/transform/staging.py`, takes raw file path(s), starts with a
copy, logs rows in and out, and returns a table at the source's own grain. No joins in staging.

- **`stg_wfp_prices`**: read with `wfp_prices.parse_csv`. Rename `admin1 → governorate`,
  `admin2 → district`, `market → market_name`, `price → price_lbp`, `usdprice → usd_official`,
  `unit → unit_raw`. Cast `date` with `format="%Y-%m-%d"`, then `month` = first of month; prices
  float; ids string. **Out of scope** (filtered by a written rule, counted, not quarantined):
  `category == "non-food"`. The "Exchange rate (unofficial)" rows go to a side table for the
  Beirut cross-check. Units: `config/units.csv` maps each raw unit to (quantity, standard unit),
  for example `900 G → 0.9, kg`; standard units are kg, L or each.
- **`stg_market_fx`**: keep `mkt_name → market_name`, `DATES → month`, `c_exchange_rate_unofficial →
  fx_lbp_per_usd`; drop "Market Average"; one row per (market_name, month).
- **`stg_wb_indicators`**: long table (indicator, year, value); nulls kept and logged.
- **`stg_imf_cpi`**: one row per (month, series) with series `cpi_all` and `cpi_food`; month from
  the SDMX period (`2019-M01` → 2019-01-01); value float; one row per key.

**Row accounting** (asserted every run, saved to `run_log`):
`raw WFP rows = loaded + quarantined + out of scope (non-food) + duplicate copies removed`.

### 5.2 Joins (Week 6, Lab 3): left join, `validate="many_to_one"`, row count unchanged, anti-join reported

- **J1** prices → market exchange rate on (`market_name`, `month`).
- **J2** prices → IMF monthly CPI on `month`.
Unmatched rows are listed in the log with a reason, never dropped.

### 5.3 Business rules (`src/transform/rules.py`, documented in `docs/business_rules.md`)

Parameters (`base_month`, `as_of`) are arguments, never read from the clock.

| Rule | Definition |
| --- | --- |
| BR1 | `price_per_unit_lbp = price_lbp / qty_in_std_unit` |
| BR2 | `usd_market = price_per_unit_lbp / fx_lbp_per_usd` (replaces WFP's official-rate dollar price); `usd_official_per_unit = usd_official / qty_in_std_unit` (WFP's official-rate dollar price on the same unit, for chart 3). `usd_official` stays per pack, as WFP delivered it, for traceability |
| BR3 | `real_price_lbp = price_per_unit_lbp × CPI(base_month) / CPI(month)` |
| BR4 | Indices, January 2019 = 100: the chained food index (5.4); CPI index = CPI / CPI(base) × 100 for overall and food CPI; exchange-rate index = rate / rate(base) × 100 |
| BR5 | Per commodity and month: `median_usd_market` = median over markets of `usd_market`; `median_usd_official_per_unit` = median over markets of `usd_official_per_unit`; `n_markets` = markets that priced it (approved 2 Dec, for chart 3). Median, not mean: robust to a wrong price in a minority of markets |

### 5.4 The chained food index (BR4), exactly

For a scope S (one governorate, or the whole country), all food commodities of S together
(decision D13: no single-commodity index):
1. For month t, take every (market, commodity) in S priced in t and in the previous priced month.
2. Change per pair = price(t) / price(previous).
3. Per commodity: geometric mean of its pairs' changes.
4. Month change = geometric mean over commodities.
5. Index(base_month) = 100; Index(t) = Index(previous) × month change.
6. A month with no matched pairs: index NULL; the next month compares with the last month that has an index.
   A scope with no price in the base month cannot start (never the case: all 8 governorates have
   January 2019 prices).
The national index runs the same chain over all markets; it is never the mean of governorate indices.
Store `n_pairs` and `n_commodities` per month so the dashboard can show coverage.
Prices before the base month are kept in the warehouse but the chain starts at the base month.

---

## 6. Data tests (exactly five; Week 5 severities)

Framework in `src/quality/`: each test returns its failing rows; one runner applies the severity
and writes `dq_test_results` (run_date, test, severity, rows_failed, status). Quarantined rows go
to `quarantine` with `reason`, `test_name`, `quarantined_at`, `run_date`.

| # | Test | Severity |
| --- | --- | --- |
| T1 | Parsed rows = the source file's record count, and never 0 (each source) | Stop |
| T2 | Usable price row: `price_lbp` present and > 0, unit known in `config/units.csv`, month between 2012-01 and the run month | Quarantine |
| T3 | Each commodity has exactly one standard unit after BR1 | Stop |
| T4 | (market, commodity, month) unique in `fact_price` | Stop |
| T5 | Every key in `fact_price` exists in its dimension | Stop |

**Logged, not tests:** anti-join counts; month-on-month jumps > 5× (column `is_outlier`, rows kept);
RTP vs WFP Beirut rate (warn if > 10% apart); IMF monthly CPI averaged per year vs World Bank
yearly inflation; new markets or commodities not seen before.

---

## 7. Warehouse (DuckDB star schema)

Grain of the fact table: **one retail price per market, commodity and month.**

| Table | Key | Columns |
| --- | --- | --- |
| `fact_price` | (`date_key`, `market_key`, `commodity_key`) | `price_lbp`, `price_per_unit_lbp`, `real_price_lbp`, `fx_lbp_per_usd`, `usd_market`, `usd_official` (per pack, as delivered), `usd_official_per_unit`, `is_outlier`, `run_date` |
| `dim_date` | `date_key` = YYYYMM | `month_start`, `year`, `quarter`, `month_name`, `cpi`, `cpi_index`, `food_cpi_index`, `fx_lbp_per_usd`, `fx_index`, `official_rate` |
| `dim_market` | `market_key` | `market_id`, `market_name`, `district`, `governorate`, `latitude`, `longitude` |
| `dim_commodity` | `commodity_key` | `commodity_id`, `commodity_name`, `category`, `unit_raw`, `std_unit`, `qty_in_std_unit` |
| `mart_food_index` | (`scope`, `month`) | `food_index`, `n_pairs`, `n_commodities`; `scope` = one of the 8 governorates or "National"; always all food (D13), so there is no commodity column. 9 scopes × 92 months (2019-01 to the latest price month) |
| `mart_commodity_price` | (`commodity`, `month`) | `median_usd_market`, `median_usd_official_per_unit`, `n_markets` (BR5): one dollar price per commodity and month for chart 3, all 29 food commodities, all months from 2012 (D8) |
| `quarantine`, `dq_test_results`, `run_log` | | operations tables |

- Surrogate keys are deterministic (ordered by the WFP natural ids), so a re-run gives the same keys.
- **Publish replaces, never appends**, inside one transaction; a failure leaves the previous tables.
- Guard: if the new fact table has fewer than 95% of the previous run's rows, stop before replacing.
- Re-run proof for the report: run twice, compare each table's `count(*)` and checksum.

**Implementation (2 Dec, branch `warehouse-star-schema`):** `src/load/star.py` builds the tables
(schema written once in `star.TABLE_COLUMNS`; keys numbered in the order of WFP's numeric ids);
`src/load/warehouse.py` publishes:
0. schema check: each table has exactly the columns of `TABLE_COLUMNS`;
1. the new tables are registered in DuckDB as `new_<table>` (queryable, not stored);
2. T4 and T5 run in SQL on the new tables (`checks.t4_fact_key_unique`, `t5_fact_keys_in_dims`);
3. size guard (`config.PUBLISH_MIN_RATIO` = 0.95); 4. new markets or commodities logged;
5. `CREATE OR REPLACE` of the six tables inside one transaction; any error → `ROLLBACK`.
`record_quality` stores `dq_test_results` and `quarantine` (explicit DDL) per run date: delete this
run date's rows, insert (history kept, re-runs not duplicated). `table_checksums`: `count(*)` and
`sum(hash(row))` per table. `dim_date` covers 2012-01 to the latest price month (176 months);
`official_rate` is NULL for 2026 (no World Bank value yet).

---

## 8. Running (Week 7)

```
python run_pipeline.py --run-date 2026-12-07 [--skip-extract] [--force-download] [--raw-dir DIR] [--db FILE]
```

- `--run-date` defaults to yesterday (`src.runtime.default_run_date`, the only clock read that decides
  what to process). `src.runtime.now_timestamp` reads it only to record times (`started_at`,
  `finished_at`, `quarantined_at`), never for logic.
- `--skip-extract` uses the newest raw files already on disk (demo safety, CI, Run button): per
  source, the newest run-date folder holding a complete set of its files (`extract.run.newest_saved`).
- `main()`: extract (with `with_retries`) → stage → test → build_marts → publish → `record_run`,
  inside `try/except`; on failure log the error, record the failed run, `raise SystemExit(1)`.
- `run_log` columns: `run_date`, `started_at`, `finished_at`, `status`, `rows_loaded`,
  `rows_quarantined`, `rows_out_of_scope`, `rows_duplicate` (added 2 Dec so the row accounting of
  section 5.1 can be read back from the table), `error`. One row per run, appended (an audit log).
- Failed runs: `run_log` row with `status = failed` and the error; `dq_test_results` and
  `quarantine` are written if any test ran; exit code 1.
- HDX "unchanged" state (`hdx.save_state`) is saved only after publish succeeds.
- Log: `timestamp LEVEL message`, row counts at every hand-off, last line states the outcome.

---

## 9. Dashboard (Dash, `dashboard/app.py`, `debug=False`, reads only the warehouse)

Open a short read-only DuckDB connection per query and close it (the pipeline may be writing).

**Answer tab**. Two filters (D13): the **governorate** dropdown (8 governorates + "National") drives
the KPI tiles, chart 1 and chart 2; the **commodity** dropdown (all 29 food commodities, from
`dim_commodity`) drives chart 3 only.
- "Data as of" line: last successful `run_date` from `run_log` and the latest price month.
- KPI tile 1: food index today as "×N since January 2019", with the dollar and CPI multiples under it.
- KPI tile 2: food index change vs previous month, with the month before for comparison.
- Chart 1 (line, linear axis from 0): food index, CPI index, exchange-rate index since 2019-01.
- Chart 2 (sorted horizontal bars): % change since 2019-01 per governorate; the selected one highlighted.
- Chart 3 (line), from `mart_commodity_price` (BR5), for the chosen commodity, since 2019-01: two
  lines, `median_usd_market` and `median_usd_official_per_unit` (US$ per standard unit; the axis
  title names the unit from `dim_commodity.std_unit`, e.g. "US$ per kg"). A price, not an index,
  so every commodity has data. Not filtered by governorate. Hover shows the month, both prices and
  `n_markets`. A dashed vertical line at June 2023 labelled "WFP switches from 27 markets to 8
  governorate series".
- Callbacks only filter rows and pick columns; all calculations stay in the pipeline.

**Pipeline tab**
- Architecture diagram image; last runs from `run_log`; row accounting of the latest run as bars;
  the 5 tests from `dq_test_results`; the `quarantine` table.
- **Run button**: run-date picker (default yesterday) + "use saved raw files" checkbox (ticked =
  `--skip-extract`). Starts `python run_pipeline.py ...` with `subprocess.Popen`; a `dcc.Interval`
  shows `logs/run_<run_date>.log` live; button disabled while running; lock file
  `data/state/run.lock`; on finish, refresh both tabs; a failed run shows in red. Local use only.

---

## 10. Unit tests (exactly four, pytest, no network)

| # | Checks |
| --- | --- |
| U1 | `parse_csv` keeps every real row, with and without a `#` tag row |
| U2 | Unit conversion (BR1): known units give the right quantity and standard unit; an unknown unit is flagged |
| U3 | Chained index: known example (100 → 104.9 → 115.4); a commodity appearing or disappearing causes no jump; a gap month is NULL and the chain continues |
| U4 | Publishing twice into a temporary DuckDB gives identical counts and checksums |

---

## 11. CI (the bonus extension)

`.github/workflows/ci.yml`, on push and pull request, Ubuntu, Python 3.11:
checkout → install requirements → `pytest -v` → `run_pipeline.py --skip-extract --raw-dir tests/fixtures/raw --db ci.duckdb` → the same command again.
Fixtures: small real samples (about 200 rows of WFP and RTP, the World Bank pages, the IMF CPI
responses) committed in `tests/fixtures/raw/`, with a README naming the sources and licences.
README gets a CI status badge. The report shows a green run.

---

## 12. Report and presentation

**Report (6 to 8 pages):** question and users; sources and profiling findings (peg, line 2,
coverage, CAS publishing only its latest month and the switch to the IMF API); architecture; extraction; transformation and quality with the row-accounting chart;
star schema and grain; results with dashboard screenshots; running and the re-run proof;
limitations (FX rates are model estimates and the same in every market; chained index without
weights and with a changing basket); AI disclosure.

**Talk (10 min):** question and sources (2) → architecture (2) → live run with `--skip-extract`
and the Pipeline tab (2) → Answer tab (2) → one data problem and its fix: the official-rate
peg, and the chained index (2).

---

## 13. Coding rules for this project

- The student must be able to explain **every line** in the oral questions. Prefer plain, readable
  pandas and SQL over clever code. Small functions with one job each, short docstrings that name
  the lecture method they apply (W1 to W7, Labs 1 to 3).
- Every step logs its row count in and out.
- No constants hidden in functions: settings go in `src/config.py`, mappings in `config/*.csv`.
- Never read the clock outside `src.runtime` (`default_run_date` decides what to process;
  `now_timestamp` only records times).
- Never edit files under `data/raw/`.
- `.env`, `data/` and `logs/` are never committed.
- Commit small and often with clear messages.
