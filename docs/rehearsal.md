# Rehearsal guide: the 10-minute talk and the live run

Talk: 10 minutes + 5 minutes of questions, 8 to 11 December 2026. Slides:
`docs/slides/food-prices-lebanon.pptx` (17 slides; speaker notes on every slide give the
timing). Rehearse twice with the live run (plan, schedule).

## Before the talk (10 minutes before)

1. Open a terminal in the project folder and activate the venv (`.venv\Scripts\activate`).
2. Check that nothing is left from an interrupted run: `data/state/run.lock` must not exist
   (delete it if it does and no run is going on).
3. `pytest -v` → 4 passed (shows the environment works).
4. Start the dashboard: `python -m dashboard.app`, open http://127.0.0.1:8050, zoom the browser to
   about 125% so the room can read it. Leave it on the **Pipeline** tab.
5. Open the slides in PowerPoint, presenter view (notes visible to you only).
6. Have a second terminal ready with this line typed, for the fallback:
   `python run_pipeline.py --skip-extract`

The live run uses **saved raw files** (`--skip-extract`): no network, about 3 seconds. The run date
defaults to yesterday; the files used are the newest complete ones on disk (run date 2026-12-01).

## The talk, minute by minute

This table follows the first draft of the slides (14 slides). In the final deck the order and the slide
numbers differ (the live run is slide 12): follow the timings in its speaker notes.

| Time | Slide | Say / do |
| --- | --- | --- |
| 0:00 | 2. The question | Read it; the user (cash-transfer analyst); descriptive only |
| 0:45 | 3. Sources | Four sources; CAS publishes only its latest month → IMF API (same CAS index) |
| 1:30 | 4. Architecture (1/2) | Sources → extract (raw files untouched, manifest) → stage and test → joins and rules; one command per run date |
| 2:15 | 5. Architecture (2/2) | Publish (T4, T5, 95% size guard, one transaction) → DuckDB → dashboard (read-only, Run button) |
| 3:00 | 6. Star schema | The grain; three dimensions, surrogate keys; T4 checks the grain, T5 the keys; two marts |
| 3:30 | 7. Quality | Five tests and their severities; row accounting adds up; re-run proof; CI, incl. the 3 bad rows quarantined |
| 4:00 | 8. Live run | Switch to the browser, Pipeline tab: tick "use saved raw files", press **Run**; watch the log; new run_log row; 8 tests pass |
| 6:00 | 9. Answer | Answer tab, National: ×63.2 food, ×59.1 dollar, ×82.2 CPI; the dollar moved first |
| 7:00 | 10. Governorates | Change the governorate filter to Beirut, then Akkar: tiles, charts 1 and 2 follow |
| 8:00 | 11. Problem 1 | WFP's dollar prices use the official peg; bread Dec 2022: US$0.51 vs US$14.61 |
| 9:00 | 12. Problem 2 | Coverage chart; three options; chained index; worked example = unit test U3 |
| 10:00 | 14. Questions | |

## If something goes wrong in the live run

| Problem | What to do |
| --- | --- |
| The Run button says a run is already going on | A lock file is left over: delete `data/state/run.lock`, press Run again |
| The run fails (red message) | Read the last log line aloud: the failure path is a feature (exit code 1, recorded in run_log). Then run the fallback command in the terminal |
| The dashboard does not answer | Run `python run_pipeline.py --skip-extract` in the terminal and show the last log line and `logs/run_<date>.log`; show the Answer slides (13 and 14) |
| No network in the room | Nothing changes: the live run never uses the network |

## Questions to expect (and where the answer is in the code)

| Question | Short answer | Show |
| --- | --- | --- |
| Why a chained index and not a fixed basket? | The 2019 basket disappears by 2023 and never had bread; chaining uses only changes of the same item in the same market | `src/transform/rules.py`, `chained_index`; plan 3.4 |
| What happens if a price is bad? | T2 quarantines it with a reason; the rest of the run goes on | `src/quality/checks.py` `t2_usable_price`; `quarantine` table |
| What if the run fails half-way? | Publishing is one transaction: the old tables stay; the run is recorded as failed; exit code 1 | `src/load/warehouse.py` `publish`; `run_pipeline.py` `main` |
| How do you know a re-run gives the same result? | Counts and checksums identical over four runs; unit test U4 | `warehouse.table_checksums`; `tests/test_units.py` |
| Why not use WFP's `usdprice`? | It is converted at the official peg (1,505 until 2022) | BR2 in `rules.py`; chart 3 |
| Why DuckDB? | One file, SQL, fast for analytics, no server; read-only connections for the dashboard | `src/load/warehouse.py` |
| How do you avoid downloading the same file twice? | HDX `last_modified` is compared with the saved state; the state is saved only after a successful publish | `src/extract/hdx.py`; `save_hdx_state` |
| What does `--skip-extract` pick? | For each source, the newest run-date folder with a complete set of files | `src/extract/run.py` `newest_saved` |
| Why does the food index rise less than the CAS food CPI? | Different baskets and methods; direct price ratios (×49 to ×97) agree with my index; descriptive, no cause claimed | plan 4.1; report section 7 |
| What does CI do? | On every push: install, 4 unit tests, the pipeline twice on real samples, then once on a sample with 3 made-up bad rows that must all be quarantined | `.github/workflows/ci.yml`; `tests/fixtures/README.md`; `tests/fixtures/check_quarantine.py` |
| T2 quarantined 0 rows in your run: does quarantine work? | Yes: CI injects a price of 0, the unit `2 BOXES` and a 2031 date; all 3 go to `quarantine` with their reason, the run succeeds (201 = 130 + 3 + 68 + 0) | `tests/fixtures/raw_bad/`; `src/quality/runner.py` `quarantine` |
| How does `chained_index` compute the chain? | Month-to-month ratios of the same commodity in the same market; geometric mean over markets, then over commodities (logs averaged with NumPy, `bincount` sums per group); the index is multiplied by each month's change | `src/transform/rules.py` `chained_index` |
| `stop_on` vs `quarantine` in the runner? | `stop_on` raises and the run fails (Stop severity); `quarantine` moves the failing rows to the quarantine table and returns the rest (Quarantine severity) | `src/quality/runner.py` |
| Why does the Run button use `Popen` and a lock file? | `Popen` starts the pipeline as a separate process so the dashboard keeps answering while it runs; the lock file (opened with mode `"x"`) makes a second click fail instead of starting a second run; the dashboard opens DuckDB read-only so it never blocks the writer | `dashboard/run_button.py`; `dashboard/data.py` |
| Why do IMF and World Bank inflation match to 0.00? | The World Bank takes Lebanon's CPI from the IMF, so the cross-check confirms my parsing and averaging, not a second, independent opinion | `src/quality/crosschecks.py` |

Be ready to explain **any line** of the code (course rule): re-read `run_pipeline.py`,
`src/transform/rules.py`, `src/load/warehouse.py` and `dashboard/app.py` the day before.

## Before submitting (deadline Tuesday 8 December 2026, 9:00 AM)

1. Report (`docs/report/report.docx`): read it through, including section 10, the AI disclosure.
2. Slides: adjust wording to how you speak.
3. Export both PDFs: `powershell -File tools/export_pdf.ps1` (or Save As PDF in Word and PowerPoint).
4. If you re-run the pipeline with new downloads before submitting, the numbers may change: then
   re-take the dashboard screenshots and update the numbers, or keep the data of run 2026-12-01.
5. Merge the last PR, then tag the release: `git tag v1.0 && git push origin v1.0`.
   The repository must be public, or private with the instructor added as a collaborator.
6. Upload to Blackboard: the GitHub repository link, `report.pdf`, `slides.pdf`.
