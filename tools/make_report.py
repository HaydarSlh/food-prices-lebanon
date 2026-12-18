"""Generate the course report as a .docx (plan section 12), then Word exports the PDF.

Run from the project root, after tools/make_figures.py:
    pip install -r tools/requirements.txt
    python tools/make_report.py                        # writes docs/report/report.docx
    powershell -File tools/export_pdf.ps1              # fills in the contents page, writes report.pdf

This file holds the content of the report; its look (colours, fonts, boxes) is in report_style.py.
Running it again overwrites edits made in Word. Markup in the text: **bold** and `code`.
"""
from docx.shared import Pt

from report_style import (FIG, GREEN, MUTED, SANS, SANS_BOLD, border, bullets,
                          contents, counts, doc, figure, heading, label, new_section, note, panel, para,
                          picture_behind_text, set_font, table, two_sided_line)

OUT = "docs/report/report.docx"
TITLE = "Food prices in Lebanese markets since 2019"
COURSE = "DSC 620 Data Engineering"

# ---------------------------------------------------------------- cover
first = doc.add_paragraph()
first.paragraph_format.space_after = Pt(0)
picture_behind_text(first, FIG / "report_cover.png", 21.0)
label(f"{COURSE.upper()}  •  COURSE PROJECT REPORT", SANS, 9, "#dfe9e2", after=10)
for line in ["Food prices in", "Lebanese markets", "since 2019"]:
    label(line, size=31, colour="#ffffff", after=0)
label("A data pipeline that compares food prices with", SANS, 11, "#dfe9e2", before=14, after=1)
label("consumer prices and the dollar, by governorate", SANS, 11, "#dfe9e2", after=0)

label("Bars: the national food price index, every month from January 2019 (100) to August 2026 (6,323)",
      SANS, 8, MUTED, before=84, after=34)
for name, lines in [("PREPARED BY", ["Haidar Saleh", "Student ID 202205435, working alone"]),
                    ("INSTRUCTOR", ["Dr. Audi"]),
                    ("CODE, DATA TESTS, CI AND DASHBOARD",
                     ["github.com/HaydarSlh/food-prices-lebanon", "Tag v1.0"])]:
    label(name)
    label(lines[0], size=13, colour=GREEN, after=1)
    for line in lines[1:]:
        label(line, SANS, 9.5, MUTED, after=0)
    label("", after=16)
cover_footer = doc.sections[0].footer.paragraphs[0]
two_sided_line(cover_footer, f"Course: {COURSE}, Fall 2026")
set_font(cover_footer.add_run("December 2026"), SANS_BOLD, 9, GREEN)
border(cover_footer, "top", space=6)

# ---------------------------------------------------------------- summary and contents
new_section("lowerRoman", TITLE, f"{COURSE}  •  Course project")
label("Summary", size=19, colour=GREEN, after=8)
border(doc.paragraphs[-1], "bottom")
para("This report describes a data pipeline that measures how food prices have moved in each Lebanese "
     "governorate since January 2019, next to consumer prices and the market exchange rate. It is built "
     "for a food-security analyst who sets the value of a cash transfer.")
para("One command extracts four public sources (WFP, two from the World Bank, and the IMF), cleans and "
     "tests them, joins them, applies five business rules and publishes a star schema in DuckDB that a "
     "dashboard reads. Of the 40,702 rows in the WFP file, 34,134 are loaded and every other row is "
     "accounted for. Five data tests and four unit tests guard the run, and running it again gives "
     "identical tables.")
para("In August 2026 food prices were 63 times their January 2019 level, while consumer prices rose ×82.2 "
     "and the dollar ×59.1. The rise differs by governorate, from ×51.4 in Akkar to ×73.0 in Beirut. The "
     "official CAS food index rose much more (×327.8); the report documents this gap and does not claim "
     "a cause.")
para("Every number in this report comes from the pipeline run of run date 2026-12-01.", 9, MUTED, after=4)
label("Contents", size=19, colour=GREEN, before=20, after=6)
border(doc.paragraphs[-1], "bottom")
contents()

# ---------------------------------------------------------------- the report itself, from page 1
new_section("decimal", TITLE, f"{COURSE}  •  Course project")

# ---------------------------------------------------------------- 1
heading("1", "Question and users")
panel("The question", "Since January 2019, how has a monthly food price index (January 2019 = 100) moved in each "
     "Lebanese governorate, compared with the consumer price index and the market exchange-rate index?")
para("The user is a WFP or NGO food-security analyst who sets the value of a cash transfer. They need "
     "to know how much more the same food costs than at the start of the crisis, where it costs most, "
     "and whether prices still follow the dollar. The analysis is **descriptive**: it shows three indices "
     "side by side and never claims that one causes another.")

# ---------------------------------------------------------------- 2
heading("2", "Sources and profiling findings")
table("The four sources", ["Source", "Type and access", "Volume (run 2026-12-01)", "Update frequency", "Terms"], [
    ["WFP food prices, Lebanon (HDX)", "CSV file, found through the HDX catalogue API",
     "40,702 monthly retail prices, 2012-08 to 2026-08, 27 markets, 8 governorates",
     "Monthly prices; HDX updates the file every 30 days", "CC BY-IGO"],
    ["World Bank Real Time Prices, Lebanon (HDX)", "CSV file, HDX catalogue API",
     "4,928 rows: monthly market (unofficial) LBP per US$ rate, 27 markets + \"Market Average\", "
     "2012-01 to 2026-08", "Monthly rates; HDX updates the file every 14 days", "CC BY"],
    ["World Bank Indicators API", "REST API, paginated JSON",
     "78 values: CPI level, inflation %, official rate; yearly, 2000 to 2025", "Yearly values", "CC BY 4.0"],
    ["IMF Consumer Price Index API", "REST API, SDMX 2.1 XML",
     "352 values: Lebanon's monthly CPI from CAS, all items and food, 2012-01 to 2026-08",
     "Monthly values", "Reuse with attribution"],
], [3.3, 2.8, 5.3, 3.1, 2.1])
para("The update frequencies of the two HDX files are the ones HDX records for each dataset "
     "(`data_update_frequency` in its catalogue). The pipeline is built to run once a day: an HDX file "
     "that has not changed since the last successful run is not downloaded again (section 4).", 9, MUTED)
heading("2.1", "What profiling showed")
para("Profiling each file before writing any cleaning code gave the rules of the pipeline:")
bullets([
    "**Line 2 is data.** The WFP file has no `#` tag row: its second line is a real price (Akkar, "
    "August 2012). Code that skips line 2 \"to remove the tags\" would silently lose a price. Unit test "
    "U1 guards this.",
    "**WFP's dollar prices use the official peg.** `price / usdprice` is about 1,505 every year from "
    "2012 to 2022, 14,999 in 2023 and 89,500 after. In May 2022 these dollar prices were about 19 times "
    "too high. I therefore compute my own dollar price with the market rate (BR2) and keep WFP's for "
    "comparison (chart 3).",
    "**Coverage changes over time** (Figure 1): 10 food commodities in January 2019, bread, rice, sugar "
    "and flour only from March 2021, and from June 2023 one series per governorate instead of 27 "
    "markets. This decided the index method (section 5).",
    "**Market exchange rates** come in the same 27 market names as WFP, plus \"Market Average\", and "
    "the rate is identical in every market each month. Beirut's rate is within 3% of WFP's own "
    "unofficial rate over 76 months.",
    "**CAS publishes only its latest month.** The planned CPI source, the Central Administration of "
    "Statistics workbook, holds October 2026, September 2026 and October 2025 only; its archive has "
    "PDFs to 2013. It cannot give a monthly CPI from 2019. The IMF republishes the same CAS index every "
    "month through a free API, so I switched to it: the numbers are still CAS's own.",
])
figure("report_coverage.png", "Food commodities priced by WFP each month (all markets). The basket of January 2019 "
       "cannot be followed to 2026.")

# ---------------------------------------------------------------- 3
heading("3", "Architecture")
figure("report_architecture.png", "Architecture: one command, `run_pipeline.py`, runs every step for one run date.")
para("The pipeline has three layers. **Raw**: `data/raw/<source>/<run date>/`, the files exactly as "
     "downloaded, never edited, so any run can be repeated from them. **Staging**: each source cleaned "
     "and tested on its own (in memory, as pandas tables), then joined and the business rules applied. "
     "**Warehouse**: the DuckDB file with the star schema, the two marts and the operations tables "
     "(`run_log`, `dq_test_results`, `quarantine`); it is the only layer the dashboard reads.")
para("One command runs everything for one **run date**: "
     "`python run_pipeline.py --run-date 2026-12-01`. The run date, not the clock, decides what is "
     "processed (yesterday by default). The tools are Python 3.12, pandas, DuckDB for the warehouse, Dash "
     "for the dashboard, pytest for the unit tests and GitHub Actions for CI. Settings live in "
     "`src/config.py`, the unit table in `config/units.csv`, and each layer has its own package "
     "(`src/extract`, `src/transform`, `src/quality`, `src/load`).")

# ---------------------------------------------------------------- 4
heading("4", "Extraction")
bullets([
    "**HDX files** (WFP, exchange rates): the HDX catalogue API gives the download URL and the file's "
    "`last_modified`. If it is unchanged since the last successful run, the saved file is reused "
    "instead of downloaded again (the state is saved only after a successful publish).",
    "**World Bank API**: paginated JSON, every page saved; test T1 checks that no page is missing.",
    "**IMF API**: one SDMX XML answer per series. If the request fails, the newest saved answer is "
    "reused with a WARNING; if there is none, the run stops.",
    "Every request has a timeout, an honest User-Agent and retries on temporary errors (2 s, then 4 s). "
    "Raw files are saved untouched in `data/raw/<source>/<run date>/`, with one line per file in "
    "`manifest.jsonl` (URL, time, size, SHA-256). Raw files are never edited.",
])

# ---------------------------------------------------------------- 5
heading("5", "Transformation and quality")
heading("5.1", "Staging and joins")
para("**Staging** cleans each source on its own, in the six steps of Week 5: rename, cast, standardize, "
     "placeholders to NULL, one row per key, flag. Out-of-scope rows (WFP's fuels and exchange rate, the "
     "RTP \"Market Average\") are removed by a written rule and counted, not quarantined. Units are "
     "converted with `config/units.csv` (for example `900 G` → 0.9 kg).")
para("**Joins** (Week 6, Lab 3) are left joins checked with `validate=\"many_to_one\"`; the row count "
     "must not change and unmatched rows are reported. J1 adds the market exchange rate of the price's "
     "own market and month; J2 adds the CPI of the month. Both matched 34,134 of 34,134 rows.")
heading("5.2", "Business rules")
table("The five business rules", ["Rule", "Definition"], [
    ["BR1", "price per standard unit = price / quantity in the standard unit (kg, L or each)"],
    ["BR2", "US$ at the market rate = price per unit / market rate; WFP's official-rate dollar price per "
            "unit kept for comparison"],
    ["BR3", "real price = price per unit × CPI(January 2019) / CPI(month)"],
    ["BR4", "indices, January 2019 = 100: CPI, food CPI, exchange rate, and the chained food index"],
    ["BR5", "per commodity and month: median over markets of both dollar prices, and the number of markets"],
], [1.4, 15.2])
heading("5.3", "Decision record: why a chained food index")
para("A fixed January 2019 basket would be empty from June "
     "2023 and could never include bread (Figure 1). I compared three options: a chained index; a fixed "
     "basket of the three commodities that last (cabbage, eggs, oil); a fixed basket of 11 staples with "
     "base March 2021, which loses 2019 to 2021 and changes the question. I chose the **chained index**: "
     "each month, for every commodity, the change of the same commodity in the same market since the "
     "previous month is taken; the geometric mean over markets, then over commodities, gives the month's "
     "change, and the index is multiplied by it. Worked example: 100 → 104.9 → 115.4 → 113.1 (unit test U3). The "
     "national index runs the same chain over all markets.")
note("Why the chain does not break",
     "Only changes enter the chain, never price levels, so a commodity appearing or disappearing causes "
     "no jump, and the June 2023 switch causes no break (all 152 June 2023 prices have a May 2023 price "
     "in the same market).")
heading("5.4", "Data tests and row accounting")
para("Exactly five tests, each with a Week 5 severity; the runner writes every result to "
     "`dq_test_results`, and quarantined rows go to `quarantine` with the reason.")
table("The five data tests", ["Test", "Checks", "Severity", "Run 2026-12-01"], [
    ["T1", "parsed rows = the file's record count, never 0 (each of the 4 sources)", "Stop", "pass (4 of 4)"],
    ["T2", "usable price: present and > 0, unit known, month in range", "Quarantine", "pass, 0 rows (CI: 3 of 3 bad rows)"],
    ["T3", "each commodity has exactly one standard unit", "Stop", "pass"],
    ["T4", "(market, commodity, month) unique in fact_price", "Stop", "pass"],
    ["T5", "every key of fact_price exists in its dimension", "Stop", "pass"],
], [1.2, 8.8, 2.4, 4.2])
para("Logged checks, not tests: unmatched join rows; month-on-month jumps above 5× (198 rows flagged "
     "`is_outlier` and kept, e.g. tomato paste in April 2021, about 10× in 21 of 22 markets and back the "
     "next month); the RTP vs WFP Beirut rate (largest gap 2.83%); IMF inflation averaged per year vs the "
     "World Bank's yearly inflation (identical to 0.00 points, 2013 to 2025). **Row accounting** is "
     "asserted every run: raw rows = loaded + quarantined + out of scope + copies, here "
     "40,702 = 34,134 + 0 + 6,568 + 0 (Figure 3).")
figure("dash_row_accounting.png", "Row accounting of the run, from the dashboard's Pipeline tab.", 14.0, frame=True)

# ---------------------------------------------------------------- 6
heading("6", "Data model: star schema and grain")
para("The warehouse is one DuckDB file. The grain of the fact table is **one retail price per market, "
     "commodity and month**.")
heading("6.1", "Why this grain")
para("It is the finest level at which WFP publishes a price, so no information is "
     "lost, and every answer the dashboard needs is an aggregation of it: a governorate, the nation, or a "
     "commodity's median over markets. The chained index (BR4) compares the same commodity in the same "
     "market from one month to the next, which needs exactly this level. A coarser grain (for example "
     "one row per governorate) would already have mixed markets and could not be chained. What belongs "
     "to a market, a commodity or a month is stored once in its dimension instead of on every price, "
     "and data test T4 checks the grain on every run.")
table("The tables of the warehouse", ["Table", "Key", "Rows", "Contents"], [
    ["fact_price", "date, market, commodity", "34,134", "LBP price, price per unit, real price, market rate, "
     "US$ at market and official rate, outlier flag, run date"],
    ["dim_date", "YYYYMM", "176", "month, CPI and food CPI indices, market rate and its index, official rate"],
    ["dim_market", "market_key", "27", "name, district, governorate, coordinates"],
    ["dim_commodity", "commodity_key", "29", "name, category, raw unit, standard unit, quantity"],
    ["mart_food_index", "scope, month", "828", "chained food index: 8 governorates + National × 92 months"],
    ["mart_commodity_price", "commodity, month", "2,279", "median US$ prices per unit (BR5), markets"],
    ["run_log, dq_test_results, quarantine", "", "", "operations: one row per run, per test, per bad row"],
], [4.3, 3.2, 1.5, 7.6], right=(2,))
heading("6.2", "Keys and publishing")
para("Surrogate keys are numbered in the order of WFP's own ids, so a re-run gives the same keys. "
     "**Publishing replaces, never appends**: the new tables are first checked (schema, T4, T5, and a "
     "size guard that stops if the fact table shrinks below 95% of the stored one), then all six are "
     "replaced inside one transaction. Any error rolls back and leaves yesterday's tables in place.")
figure("report_star_schema.png", "The star schema: `fact_price` and its three dimensions, and the two marts the "
       "dashboard reads. Columns as in `src/load/star.py`; row counts of run 2026-12-01.")

# ---------------------------------------------------------------- 7
heading("7", "Results")
para("The dashboard has two tabs. The **Answer** tab (Figures 5 to 8) has a governorate filter (tiles, "
     "charts 1 and 2) and a commodity filter (chart 3); every chart has a table view with the same "
     "numbers, one y-axis starting at 0 and colours checked for colour-blind readers.")
figure("dash_tiles.png", "KPI tiles, National, August 2026.", 14.0, frame=True)
figure("dash_chart1_indices.png", "Chart 1: food price index, CPI and exchange-rate index, January 2019 = 100.",
       14.0, frame=True)
note("Answer: food prices are 63 times their January 2019 level",
     "National, August 2026: index 6,323. Over the same period consumer prices rose ×82.2 and the dollar "
     "×59.1. Food prices rose a little more than the dollar and less than the CPI.")
heading("7.1", "What the charts show")
bullets([
    "**The dollar moved first.** The market rate jumped from 1,515 LBP (January 2019) to 98,265 (March "
    "2023), then settled near 89,500. Food prices followed with a lag; since mid-2023 the dollar is flat "
    "while the food index still rises 5 to 9% a year.",
    "**In dollars, WFP's food prices fell to about half in 2020** (prices lagged the collapsing pound) "
    "and are now back near their January 2019 level (food index ÷ dollar index = 1.07).",
    "**Governorates differ** (Figure 7): from ×51.4 in Akkar to ×73.0 in Beirut.",
    "**Official-rate dollar prices were meaningless during the crisis** (Figure 8): in December 2022 a kg "
    "of bread cost US$0.51 at the market rate but US$14.61 at the official rate. The two lines meet "
    "in 2024, when the official rate caught up.",
])
figure("dash_chart2_governorates.png", "Chart 2: % change of the food index since January 2019, by governorate.",
       14.0, frame=True)
figure("dash_chart3_commodity.png", "Chart 3: bread (pita), median US$ per kg at the market and the official rate.",
       14.0, frame=True)
heading("7.2", "A gap to report")
para("CAS's food CPI rose ×327.8 over the same period, five times my food index. "
     "Three checks show the gap lies between the sources, not in my method: direct price ratios without "
     "any chaining (cabbage ×49.4, eggs ×64.5, sunflower oil ×96.5) sit near my index and far from ×328, "
     "and in dollar terms the CAS food CPI is ×5.55 while WFP's prices are ×1.07. The two baskets and "
     "methods differ (29 WFP staples in WFP's markets vs CAS's weighted national basket); I do not claim "
     "a cause.")
note("For the analyst setting a cash transfer",
     "The dashboard shows that a value fixed in pounds before 2023 lost almost all of its value, while in "
     "dollars this basket became about 20% dearer from December 2023 to August 2026 (food index ÷ dollar "
     "index 0.88 → 1.07).")

# ---------------------------------------------------------------- 8
heading("8", "Running and the re-run proof")
para("`run_pipeline.py` runs extract → stage → T1 to T3 → joins and rules → star schema → publish (T4, T5) "
     "inside try/except. Every step logs its rows in and out to `logs/run_<run date>.log`, whose last "
     "line states the outcome; every run is recorded in `run_log`, and a failed run exits with code 1. "
     "`--skip-extract` uses the newest complete raw files already on disk (no network: for the live "
     "demo, CI and the dashboard's Run button).")
table("Four runs of the same run date", ["Run (run date 2026-12-01)", "Extraction", "Time", "Result"], [
    ["A: full run", "all four sources downloaded", "50 s", "success"],
    ["B: same command again", "WFP and RTP unchanged on HDX, reused", "11 s", "success"],
    ["**C:** `--skip-extract`", "none (saved files)", "2 s", "success"],
    ["D: fresh clone from GitHub, new venv", "all four sources downloaded", "38 s", "success"],
], [6.3, 6.3, 1.6, 2.4], right=(2,))
heading("8.1", "Running it again, and failing on purpose")
para("All four runs gave **identical row counts and checksums** (`count(*)` and the sum of row hashes) "
     "for the six tables, so publishing is idempotent. I also made runs fail on purpose: with no saved "
     "files, with a World Bank page missing (T1 fails and is recorded), and with the warehouse locked by "
     "another process. Each exited with code 1 and left the stored tables unchanged; the first two are "
     "recorded as failed in `run_log` (the third could not write to the locked file, and its log says so).")
heading("8.2", "Unit tests and CI")
para("**Unit tests** (pytest, no network): U1 `parse_csv` keeps every real row; U2 unit conversion and an "
     "unknown unit; U3 the chained index (worked example, a commodity appearing or disappearing, a gap "
     "month); U4 publishing twice gives identical tables. U1 and U4 were shown to fail on the bugs they "
     "guard against.")
para("**CI (bonus extension).** On every push and pull request, GitHub Actions installs the requirements "
     "on a fresh Ubuntu machine with Python 3.11, runs the unit tests, then runs the whole pipeline twice "
     "on small real samples of the four sources committed in `tests/fixtures/raw` (Figure 9).")
para("**Because T2 quarantined 0 rows in the real run, CI also shows the quarantine path:** a second "
     "sample, `tests/fixtures/raw_bad`, adds 3 made-up WFP rows (a price of 0, the unknown unit "
     "`2 BOXES`, a date in 2031). The run must succeed with 201 = 130 loaded + 3 quarantined + 68 out of "
     "scope + 0 copies, and `check_quarantine.py` checks the 3 rows and their reasons in `quarantine`.")
figure("ci_run.png", "A green CI run, including the bad-rows sample and its quarantine check.", 9.2)
figure("dash_tests.png", "The data-test results of the run, from the dashboard's Pipeline tab.", 13.0, frame=True)

# ---------------------------------------------------------------- 9
heading("9", "Limitations and next steps")
bullets([
    "**Exchange rates are model estimates.** The World Bank's real-time rates are modelled, and identical "
    "in every market, so the per-market join adds no local information.",
    "**The chained index has no weights and a changing basket.** Every commodity counts the same, and "
    "the basket follows what WFP priced. Chained indices drift: here downward (cabbage ×23.9 chained vs "
    "×49.4 direct; over cabbage, eggs and oil the chained ratios are 26% below the direct ones).",
    "**Coverage.** Only 10 commodities in 2019, and one series per governorate since June 2023.",
    "**Errors at the source are flagged, not fixed.** Jumps such as tomato paste in April 2021 stay in "
    "the data with `is_outlier`; the median of BR5 cannot remove a jump shared by most markets.",
    "**The comparison with CAS is descriptive.** The gap between the two food series is documented, "
    "not explained.",
])
heading("9.1", "Next steps")
para("Next steps for a team taking over the pipeline:")
bullets([
    "**Schedule it.** The pipeline already takes a run date and skips unchanged HDX files, so a daily "
    "scheduled job (cron, or a scheduled GitHub Actions workflow) can run it with no change to the code.",
    "**Weight the index.** Weight each commodity by its share in a reference food basket, so the index "
    "is less sensitive to which commodities WFP happened to price.",
    "**Explain the gap with CAS.** Compare with CAS's food sub-indices and weights, commodity by "
    "commodity, to find where the two series separate.",
    "**Review the outliers.** Send the rows flagged `is_outlier` to the data provider, and keep a "
    "reviewed list of confirmed errors that the pipeline then quarantines.",
    "**Alert on failures.** A failed run is recorded in `run_log` and exits with code 1; an e-mail or "
    "chat message on that exit code would tell the team the same day.",
])

# ---------------------------------------------------------------- 10
heading("10", "Contributions and AI disclosure")
para("**Contributions.** I did this project alone, with no partner: the plan, the design decisions "
     "and the review of every step are mine. The AI assistant's part is described below.")
para("**AI disclosure.** I made the implementation plan step by step (`docs/PLAN.md`: the question, the sources, every "
     "design decision, the tests and the order of the steps). I then used an AI agent, Claude Code "
     "(Anthropic), to write the code and implement each step of that plan, and I understand the code "
     "line by line. Where I used it:")
bullets([
    "**Code**: every layer (extraction, staging, data tests, joins and rules, star schema, publishing, "
    "dashboard, CI), one plan step at a time. Each step was on its own branch and pull request, which I "
    "reviewed and merged.",
    "**Profiling and options**: it profiled the raw files and, when a decision was needed, proposed "
    "options with their trade-offs; I chose.",
    "**Drafts**: the first drafts of the documentation, this report and the slides, generated by "
    "scripts in `tools/` from the pipeline's own outputs.",
])
para("What I changed or decided in its output, for example:")
bullets([
    "**Chart 3's official-rate line was per pack.** WFP's `usdprice` is per pack (e.g. per 900 g), so it "
    "could not be compared with my price per kg. I asked for a second column, `usd_official_per_unit`, "
    "and kept WFP's own value unchanged for traceability (BR2).",
    "**One food index per governorate, not per commodity.** The first design had an index for each "
    "commodity and for all food, in each governorate; 180 of its 270 series were empty, because 19 of 29 commodities have no January "
    "2019 price. Of the options it proposed I chose to keep only the All-food index (decision D13).",
    "**Simpler code.** I had the IMF fallback simplified, and `openpyxl` and `beautifulsoup4` removed "
    "once the CAS workbook was dropped.",
    "**Chart 3** was approved only with the median over markets (not the mean), the number of markets "
    "in the hover text and a marked line at June 2023, when WFP changed its markets.",
    "**Review.** I had the finished project reviewed by a second AI agent and had its findings fixed: a "
    "tile that showed \"‑0.0%\" (minus zero), the missing star-schema diagram (Figure 4) and a quarantine path that "
    "no run had shown (the `raw_bad` sample in CI).",
])
para("All numbers in this report come from the pipeline's own outputs.")

doc.core_properties.title, doc.core_properties.author = TITLE, "Haidar Saleh"
doc.core_properties.comments = ""
doc.save(OUT)
print("wrote", OUT, "with", counts["Figure"], "figures and", counts["Table"], "tables")
