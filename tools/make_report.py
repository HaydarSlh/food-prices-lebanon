"""Generate the course report as a .docx (plan section 12), then Word exports the PDF.

Run from the project root, after tools/make_figures.py:
    pip install -r tools/requirements.txt
    python tools/make_report.py            # writes docs/report/report.docx

This script writes the first draft. After that, the .docx is the document to edit in Word
(running the script again would overwrite the edits). Text in red is for Haidar to fill in or check.
Markup in the text: **bold** and `code`.
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FIG = Path("docs/report/figures")
OUT = Path("docs/report/report.docx")
BODY, SMALL = 10, 8.5
INK = RGBColor(0x19, 0x19, 0x19)
MUTED = RGBColor(0x66, 0x66, 0x66)
PLACE = RGBColor(0xC0, 0x20, 0x20)       # text Haidar must fill in or check

doc = Document()
for section in doc.sections:
    section.page_height, section.page_width = Cm(29.7), Cm(21.0)      # A4
    section.top_margin = section.bottom_margin = Cm(1.8)
    section.left_margin = section.right_margin = Cm(2.0)
normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(BODY)
normal.paragraph_format.space_after = Pt(4)
normal.paragraph_format.line_spacing = 1.05


# ---------------------------------------------------------------- small helpers
def add_runs(p, text: str, size: float = BODY, color=None) -> None:
    """Add text to a paragraph; **bold** and `code` parts are formatted."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**"):
            run = p.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`"):
            run = p.add_run(part[1:-1])
            run.font.name = "Consolas"
        else:
            run = p.add_run(part)
        run.font.size = Pt(size if not part.startswith("`") else size - 0.5)
        if color is not None:
            run.font.color.rgb = color


def para(text: str = "", size: float = BODY, color=None, after: float = 4, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    if align is not None:
        p.alignment = align
    add_runs(p, text, size, color)
    return p


def placeholder(text: str):
    """A paragraph in red: Haidar fills it in or checks it before submitting."""
    return para(text, color=PLACE)


def heading(text: str, level: int = 1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10 if level == 1 else 6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(13 if level == 1 else 11)
    run.font.color.rgb = INK
    return p


def bullets(items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        add_runs(p, item)


def shade(cell, hex_fill: str) -> None:
    """Background colour of a table cell (python-docx has no direct setting for it)."""
    tc_pr = cell._tc.get_or_add_tcPr()
    fill = OxmlElement("w:shd")
    fill.set(qn("w:val"), "clear")
    fill.set(qn("w:fill"), hex_fill)
    tc_pr.append(fill)


def table(header: list[str], rows: list[list[str]], widths_cm: list[float] | None = None) -> None:
    """A compact table: grey header row, small text."""
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, text in zip(t.rows[0].cells, header):
        cell.text = ""
        add_runs(cell.paragraphs[0], f"**{text}**", SMALL)
        shade(cell, "EFEFEF")
    for row in rows:
        cells = t.add_row().cells
        for cell, text in zip(cells, row):
            cell.text = ""
            add_runs(cell.paragraphs[0], text, SMALL)
    if widths_cm:
        for row in t.rows:
            for cell, width in zip(row.cells, widths_cm):
                cell.width = Cm(width)
    para("", after=2)


figure_number = 0


def figure(name: str, caption: str, width_cm: float = 16.5) -> None:
    """A picture from docs/report/figures with a numbered caption under it."""
    global figure_number
    figure_number += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(FIG / name), width=Cm(width_cm))
    para(f"**Figure {figure_number}.** {caption}", SMALL, MUTED, after=8, align=WD_ALIGN_PARAGRAPH.CENTER)


# ---------------------------------------------------------------- title
para("**Food prices in Lebanese markets since 2019: a data pipeline**", 16, INK, after=2)
para("DSC 620 Data Engineering, course project report. Haidar Saleh (202205435), working alone. "
     "Fall 2026.", SMALL, MUTED, after=1)
para("Code, data tests, CI and dashboard: GitHub repository `HaydarSlh/food-prices-lebanon` "
     "(tag `v1.0`). Every number below comes from the pipeline run of run date 2026-12-01.",
     SMALL, MUTED, after=8)

# ---------------------------------------------------------------- 1
heading("1. Question and users")
para("**Since January 2019, how has a monthly food price index (January 2019 = 100) moved in each "
     "Lebanese governorate, compared with the consumer price index and the market exchange-rate index?**")
para("The user is a WFP or NGO food-security analyst who sets the value of a cash transfer. They need "
     "to know how much more the same food costs than at the start of the crisis, where it costs most, "
     "and whether prices still follow the dollar. The analysis is **descriptive**: it shows three indices "
     "side by side and never claims that one causes another.")

# ---------------------------------------------------------------- 2
heading("2. Sources and profiling findings")
table(["Source", "Type and access", "Volume (run 2026-12-01)", "Update frequency", "Terms"], [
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
], [3.4, 3.0, 5.2, 3.0, 2.2])
para("The update frequencies of the two HDX files are the ones HDX records for each dataset "
     "(`data_update_frequency` in its catalogue). The pipeline is built to run once a day: an HDX file "
     "that has not changed since the last successful run is not downloaded again (section 4).", SMALL, MUTED)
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
figure("coverage.png", "Food commodities priced by WFP each month (all markets). The basket of January 2019 "
       "cannot be followed to 2026.")

# ---------------------------------------------------------------- 3
heading("3. Architecture")
figure("architecture.png", "Architecture: one command, `run_pipeline.py`, runs every step for one run date.")
para("The pipeline has three layers. **Raw**: `data/raw/<source>/<run date>/`, the files exactly as "
     "downloaded, never edited, so any run can be repeated from them. **Staging**: each source cleaned "
     "and tested on its own (in memory, as pandas tables), then joined and the business rules applied. "
     "**Warehouse**: the DuckDB file with the star schema, the two marts and the operations tables "
     "(`run_log`, `dq_test_results`, `quarantine`); it is the only layer the dashboard reads.")
para("Everything runs from one command for one **run date**: "
     "`python run_pipeline.py --run-date 2026-12-01`. The run date, not the clock, decides what is "
     "processed (yesterday by default). The tools are Python 3.12, pandas, DuckDB for the warehouse, Dash "
     "for the dashboard, pytest for the unit tests and GitHub Actions for CI. Settings live in "
     "`src/config.py`, the unit table in `config/units.csv`, and each layer has its own package "
     "(`src/extract`, `src/transform`, `src/quality`, `src/load`).")

# ---------------------------------------------------------------- 4
heading("4. Extraction")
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
heading("5. Transformation and quality")
para("**Staging** cleans each source on its own, in the six steps of Week 5: rename, cast, standardize, "
     "placeholders to NULL, one row per key, flag. Out-of-scope rows (WFP's fuels and exchange rate, the "
     "RTP \"Market Average\") are removed by a written rule and counted, not quarantined. Units are "
     "converted with `config/units.csv` (for example `900 G` → 0.9 kg).")
para("**Joins** (Week 6, Lab 3) are left joins checked with `validate=\"many_to_one\"`; the row count "
     "must not change and unmatched rows are reported. J1 adds the market exchange rate of the price's "
     "own market and month; J2 adds the CPI of the month. Both matched 34,134 of 34,134 rows.")
table(["Rule", "Definition"], [
    ["BR1", "price per standard unit = price / quantity in the standard unit (kg, L or each)"],
    ["BR2", "US$ at the market rate = price per unit / market rate; WFP's official-rate dollar price per "
            "unit kept for comparison"],
    ["BR3", "real price = price per unit × CPI(January 2019) / CPI(month)"],
    ["BR4", "indices, January 2019 = 100: CPI, food CPI, exchange rate, and the chained food index"],
    ["BR5", "per commodity and month: median over markets of both dollar prices, and the number of markets"],
], [1.5, 15.3])
para("**Decision record: why a chained food index.** A fixed January 2019 basket would be empty from June "
     "2023 and could never include bread (Figure 1). I compared three options: a chained index; a fixed "
     "basket of the three commodities that last (cabbage, eggs, oil); a fixed basket of 11 staples with "
     "base March 2021, which loses 2019 to 2021 and changes the question. I chose the **chained index**: "
     "each month, for every commodity, the change of the same commodity in the same market since the "
     "previous month is taken; the geometric mean over markets, then over commodities, gives the month's "
     "change, and the index is multiplied by it. Only changes enter the chain, never price levels, so a "
     "commodity appearing or disappearing causes no jump, and the June 2023 switch causes no break (all "
     "152 June 2023 prices have a May 2023 price in the same market). Worked example: 100 → 104.9 → "
     "115.4 → 113.1 (unit test U3). The national index runs the same chain over all markets.")
para("**Data tests.** Exactly five tests, each with a Week 5 severity; the runner writes every result to "
     "`dq_test_results`, and quarantined rows go to `quarantine` with the reason.")
table(["Test", "Checks", "Severity", "Run 2026-12-01"], [
    ["T1", "parsed rows = the file's record count, never 0 (each of the 4 sources)", "Stop", "pass (4 of 4)"],
    ["T2", "usable price: present and > 0, unit known, month in range", "Quarantine", "pass, 0 rows (CI: 3 of 3 bad rows)"],
    ["T3", "each commodity has exactly one standard unit", "Stop", "pass"],
    ["T4", "(market, commodity, month) unique in fact_price", "Stop", "pass"],
    ["T5", "every key of fact_price exists in its dimension", "Stop", "pass"],
], [1.2, 9.6, 2.4, 3.6])
para("Logged checks, not tests: unmatched join rows; month-on-month jumps above 5× (198 rows flagged "
     "`is_outlier` and kept, e.g. tomato paste in April 2021, about 10× in 21 of 22 markets and back the "
     "next month); the RTP vs WFP Beirut rate (largest gap 2.83%); IMF inflation averaged per year vs the "
     "World Bank's yearly inflation (identical to 0.00 points, 2013 to 2025). **Row accounting** is "
     "asserted every run: raw rows = loaded + quarantined + out of scope + copies, here "
     "40,702 = 34,134 + 0 + 6,568 + 0 (Figure 3).")
figure("dash_row_accounting.png", "Row accounting of the run, from the dashboard's Pipeline tab.", 14.5)

# ---------------------------------------------------------------- 6
heading("6. Data model: star schema and grain")
para("The warehouse is one DuckDB file. The grain of the fact table is **one retail price per market, "
     "commodity and month**.")
para("**Why this grain.** It is the finest level at which WFP publishes a price, so no information is "
     "lost, and every answer the dashboard needs is an aggregation of it: a governorate, the nation, or a "
     "commodity's median over markets. The chained index (BR4) compares the same commodity in the same "
     "market from one month to the next, which needs exactly this level. A coarser grain (for example "
     "one row per governorate) would already have mixed markets and could not be chained. What belongs "
     "to a market, a commodity or a month is stored once in its dimension instead of on every price, "
     "and data test T4 checks the grain on every run.")
table(["Table", "Key", "Rows", "Contents"], [
    ["fact_price", "date, market, commodity", "34,134", "LBP price, price per unit, real price, market rate, "
     "US$ at market and official rate, outlier flag, run date"],
    ["dim_date", "YYYYMM", "176", "month, CPI and food CPI indices, market rate and its index, official rate"],
    ["dim_market", "market_key", "27", "name, district, governorate, coordinates"],
    ["dim_commodity", "commodity_key", "29", "name, category, raw unit, standard unit, quantity"],
    ["mart_food_index", "scope, month", "828", "chained food index: 8 governorates + National × 92 months"],
    ["mart_commodity_price", "commodity, month", "2,279", "median US$ prices per unit (BR5), markets"],
    ["run_log, dq_test_results, quarantine", "", "", "operations: one row per run, per test, per bad row"],
], [3.6, 3.2, 1.4, 8.6])
para("Surrogate keys are numbered in the order of WFP's own ids, so a re-run gives the same keys. "
     "**Publishing replaces, never appends**: the new tables are first checked (schema, T4, T5, and a "
     "size guard that stops if the fact table shrinks below 95% of the stored one), then all six are "
     "replaced inside one transaction. Any error rolls back and leaves yesterday's tables in place.")
figure("star_schema.png", "The star schema: `fact_price` and its three dimensions, and the two marts the "
       "dashboard reads. Columns as in `src/load/star.py`; row counts of run 2026-12-01.")

# ---------------------------------------------------------------- 7
heading("7. Results")
para("The dashboard has two tabs. The **Answer** tab (Figures 5 to 8) has a governorate filter (tiles, "
     "charts 1 and 2) and a commodity filter (chart 3); every chart has a table view with the same "
     "numbers, one y-axis starting at 0 and colours checked for colour-blind readers.")
figure("dash_tiles.png", "KPI tiles, National, August 2026.", 14.5)
figure("dash_chart1_indices.png", "Chart 1: food price index, CPI and exchange-rate index, January 2019 = 100.")
bullets([
    "**Food prices are 63 times their January 2019 level** (National, August 2026: index 6,323). Over "
    "the same period consumer prices rose ×82.2 and the dollar ×59.1. Food prices rose a little more "
    "than the dollar and less than the CPI.",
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
       14.5)
figure("dash_chart3_commodity.png", "Chart 3: bread (pita), median US$ per kg at the market and the official rate.",
       14.5)
para("**A gap to report.** CAS's food CPI rose ×327.8 over the same period, five times my food index. "
     "Three checks show the gap lies between the sources, not in my method: direct price ratios without "
     "any chaining (cabbage ×49.4, eggs ×64.5, sunflower oil ×96.5) sit near my index and far from ×328, "
     "and in dollar terms the CAS food CPI is ×5.55 while WFP's prices are ×1.07. The two baskets and "
     "methods differ (29 WFP staples in WFP's markets vs CAS's weighted national basket); I do not claim "
     "a cause. For the analyst setting a cash transfer, the dashboard shows that a value fixed in pounds "
     "before 2023 lost almost all of its value, while in dollars this basket became about 20% dearer "
     "from December 2023 to August 2026 (food index ÷ dollar index 0.88 → 1.07).")

# ---------------------------------------------------------------- 8
heading("8. Running and the re-run proof")
para("`run_pipeline.py` runs extract → stage → T1 to T3 → joins and rules → star schema → publish (T4, T5) "
     "inside try/except. Every step logs its rows in and out to `logs/run_<run date>.log`, whose last "
     "line states the outcome; every run is recorded in `run_log`, and a failed run exits with code 1. "
     "`--skip-extract` uses the newest complete raw files already on disk (no network: for the live "
     "demo, CI and the dashboard's Run button).")
table(["Run (run date 2026-12-01)", "Extraction", "Time", "Result"], [
    ["A: full run", "all four sources downloaded", "50 s", "success"],
    ["B: same command again", "WFP and RTP unchanged on HDX, reused", "11 s", "success"],
    ["C: `--skip-extract`", "none (saved files)", "2 s", "success"],
    ["D: fresh clone from GitHub, new venv", "all four sources downloaded", "38 s", "success"],
], [5.6, 6.0, 1.4, 3.8])
para("All four runs gave **identical row counts and checksums** (`count(*)` and the sum of row hashes) "
     "for the six tables, so publishing is idempotent. I also made runs fail on purpose: with no saved "
     "files, with a World Bank page missing (T1 fails and is recorded), and with the warehouse locked by "
     "another process. Each exited with code 1 and left the stored tables unchanged; the first two are "
     "recorded as failed in `run_log` (the third could not write to the locked file, and its log says so).")
para("**Unit tests** (pytest, no network): U1 `parse_csv` keeps every real row; U2 unit conversion and an "
     "unknown unit; U3 the chained index (worked example, a commodity appearing or disappearing, a gap "
     "month); U4 publishing twice gives identical tables. U1 and U4 were shown to fail on the bugs they "
     "guard against.")
para("**CI (bonus extension).** On every push and pull request, GitHub Actions installs the requirements "
     "on a fresh Ubuntu machine with Python 3.11, runs the unit tests, then runs the whole pipeline twice "
     "on small real samples of the four sources committed in `tests/fixtures/raw` (Figure 9). "
     "**Because T2 quarantined 0 rows in the real run, CI also shows the quarantine path:** a second "
     "sample, `tests/fixtures/raw_bad`, adds 3 made-up WFP rows (a price of 0, the unknown unit "
     "`2 BOXES`, a date in 2031). The run must succeed with 201 = 130 loaded + 3 quarantined + 68 out of "
     "scope + 0 copies, and `check_quarantine.py` checks the 3 rows and their reasons in `quarantine`.")
figure("ci_run.png", "A green CI run, including the bad-rows sample and its quarantine check.", 10.5)
figure("dash_tests.png", "The data-test results of the run, from the dashboard's Pipeline tab.", 14.5)

# ---------------------------------------------------------------- 9
heading("9. Limitations and next steps")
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
heading("10. Contributions and AI disclosure")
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

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("wrote", OUT, "with", figure_number, "figures")
