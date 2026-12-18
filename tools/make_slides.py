"""Generate the presentation as a .pptx (plan section 12), then PowerPoint exports the PDF.

Run from the project root, after tools/make_figures.py:
    pip install -r tools/requirements.txt
    python tools/make_slides.py            # writes docs/slides/slides.pptx

The 10-minute talk of the plan: question and sources (1.5 min), architecture, star schema and
quality (2.5), live run (2), Answer tab (2), data problems and their fixes (2). Each slide has
speaker notes with its timing. The architecture diagram is cut in two halves (one slide each) so
it can be read on a projector.
This was the first draft of the slides. The final deck, docs/slides/food-prices-lebanon.pptx, was
made separately and is not written by this script.
"""
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

FIG = Path("docs/report/figures")
OUT = Path("docs/slides/slides.pptx")
FONT = "Segoe UI"
INK, INK_2, BLUE = RGBColor(0x19, 0x19, 0x19), RGBColor(0x66, 0x66, 0x66), RGBColor(0x25, 0x7D, 0xE0)

deck = Presentation()
deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)      # 16:9
BLANK = deck.slide_layouts[6]


# ---------------------------------------------------------------- helpers
def text_box(slide, left, top, width, height, lines, size=18, color=INK, bold_first=False, align=None):
    """A text box; `lines` is a list of strings, one paragraph each ("- " starts a bullet)."""
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    for i, line in enumerate(lines):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        bullet = line.startswith("- ")
        run = p.add_run()
        run.text = ("•  " + line[2:]) if bullet else line
        run.font.name, run.font.size, run.font.color.rgb = FONT, Pt(size), color
        run.font.bold = bold_first and i == 0
        p.space_after = Pt(8)
        if align is not None:
            p.alignment = align
    return box


def new_slide(title: str, notes: str, subtitle: str = ""):
    """A blank slide with a title (and a grey subtitle), plus the speaker notes."""
    slide = deck.slides.add_slide(BLANK)
    text_box(slide, 0.6, 0.35, 12.1, 0.8, [title], size=30, bold_first=True)
    if subtitle:
        text_box(slide, 0.6, 1.05, 12.1, 0.5, [subtitle], size=16, color=INK_2)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def picture(slide, name, left, top, width=None, height=None):
    kwargs = {}
    if width:
        kwargs["width"] = Inches(width)
    if height:
        kwargs["height"] = Inches(height)
    return slide.shapes.add_picture(str(FIG / name), Inches(left), Inches(top), **kwargs)


def crop_figure(name: str, box: tuple, new_name: str) -> str:
    """Save a part of a figure (box = left, top, right, bottom in pixels) as a new file."""
    Image.open(FIG / name).crop(box).save(FIG / new_name)
    return new_name


def big_number(slide, left, top, value, label, color=INK):
    """A large figure with a small label under it."""
    text_box(slide, left, top, 3.6, 1.0, [value], size=48, color=color, bold_first=True)
    text_box(slide, left, top + 1.0, 3.6, 0.6, [label], size=15, color=INK_2)


# ---------------------------------------------------------------- 1 title
s = new_slide("Food prices in Lebanese markets since 2019",
              "Title. Introduce yourself and the project in one sentence: a pipeline from four open "
              "sources to a dashboard that answers one question.")
text_box(s, 0.6, 1.3, 12, 0.6, ["A data pipeline: four open sources → DuckDB warehouse → dashboard"], 20, INK_2)
text_box(s, 0.6, 5.6, 12, 1.2, ["Haidar Saleh (202205435) · DSC 620 Data Engineering · December 2026",
                                "github.com/HaydarSlh/food-prices-lebanon"], 16, INK_2)

# ---------------------------------------------------------------- 2 question (45 s)
s = new_slide("The question",
              "[0:00 to 0:45] Read the question. Who uses it: a WFP or NGO analyst setting a cash "
              "transfer value; they need to know how much more food costs than in 2019, where, and "
              "whether it still follows the dollar. Descriptive: three indices side by side, no causes.")
text_box(s, 0.6, 1.5, 12, 1.6, ["Since January 2019, how has a monthly food price index (January 2019 = 100) "
                                "moved in each Lebanese governorate, compared with the consumer price index "
                                "and the market exchange-rate index?"], 24, INK)
text_box(s, 0.6, 3.6, 12, 2.6, [
    "- User: a WFP or NGO food-security analyst who sets the value of a cash transfer",
    "- They need: how much more the same food costs, where it costs most, does it still follow the dollar",
    "- Descriptive: three indices side by side, no claim that one causes another"], 20)

# ---------------------------------------------------------------- 3 sources (45 s)
s = new_slide("Four open sources, and one that failed",
              "[0:45 to 1:30] The four sources. Then the data problem found in profiling: CAS, the planned "
              "CPI source, publishes only its latest month. The IMF republishes CAS's own index monthly "
              "through a free API, so the numbers are still CAS's. Also mention line 2: the WFP file has no "
              "tag row, so line 2 is a real price (unit test U1).")
text_box(s, 0.6, 1.5, 7.2, 4.8, [
    "- WFP food prices (HDX, CSV): 40,702 prices, 27 markets, 2012 to 2026",
    "- World Bank real-time exchange rates (HDX, CSV): market LBP per US$",
    "- World Bank Indicators API (JSON, paginated): yearly CPI, official rate",
    "- IMF CPI API (SDMX XML): Lebanon's monthly CPI, all items and food"], 19)
text_box(s, 8.2, 1.5, 4.6, 4.8, [
    "Found in profiling",
    "- CAS's CPI workbook holds only its latest month → switched to the IMF API, which republishes CAS's index",
    "- WFP line 2 is a real price, not a tag row",
    "- WFP's dollar prices use the official peg"], 17, bold_first=True)

# ---------------------------------------------------------------- 4 architecture, left half (45 s)
# architecture.png is 2320 x 660 px: the first four boxes end near x = 1310, the boxes end near y = 440
# (below them is the bar of the one command, written in the subtitle instead)
s = new_slide("Architecture (1/2): extract, stage and test, rules",
              "[1:30 to 2:15] Walk the diagram left to right. One command per run date: the run date "
              "decides what is processed, never the clock. Extract saves raw files untouched with a "
              "manifest (URL, size, SHA-256); HDX files are reused when unchanged. Staging in Week 5's six "
              "steps per source, tests T1 to T3 (T2 quarantines bad rows). Joins J1, J2 with many_to_one "
              "checks, rules BR1 to BR5.",
              "python run_pipeline.py --run-date 2026-12-01 [--skip-extract]: every step, one log, one run_log row")
picture(s, crop_figure("architecture.png", (0, 0, 1312, 444), "architecture_1.png"), 0.6, 2.0, width=12.1)

# ---------------------------------------------------------------- 5 architecture, right half (45 s)
s = new_slide("Architecture (2/2): publish → warehouse → dashboard",
              "[2:15 to 3:00] Publish: T4 and T5 on the new tables, a size guard (the fact table may not "
              "shrink below 95%), then all tables replaced in one transaction: any error rolls back and "
              "yesterday's tables stay. The dashboard only reads (read-only connections); its Run button "
              "starts the same command as the terminal.",
              "The dashboard's Run button starts the same command")
picture(s, crop_figure("architecture.png", (1330, 0, 2320, 444), "architecture_2.png"), 1.4, 1.8, width=10.5)

# ---------------------------------------------------------------- 6 star schema (30 s)
s = new_slide("Star schema: one price per market, commodity and month",
              "[3:00 to 3:30] The grain of fact_price: one retail price per market, commodity and month. "
              "Three dimensions with surrogate keys numbered in WFP's id order, so a re-run gives the same "
              "keys; date_key is YYYYMM. T4 checks the grain (the three keys are unique), T5 that every key "
              "is in its dimension. The two marts are pre-computed for the dashboard: the chained food "
              "index (BR4) and median dollar prices (BR5).")
picture(s, "star_schema.png", 0.9, 1.35, height=5.85)

# ---------------------------------------------------------------- 7 quality (30 s)
s = new_slide("Quality is part of every run",
              "[3:30 to 4:00] Five data tests with Week 5 severities: Stop or Quarantine. Every raw row is "
              "accounted for: 40,702 = 34,134 loaded + 0 quarantined + 6,568 out of scope + 0 copies. "
              "Re-run proof: four runs, identical counts and checksums. CI runs the tests and the pipeline "
              "on real samples at every push, and once on a sample with 3 made-up bad rows (price 0, unknown unit, "
              "a 2031 date): all 3 must be quarantined while the run succeeds.")
text_box(s, 0.6, 1.4, 5.6, 5.2, [
    "- T1 record counts (Stop)",
    "- T2 usable price (Quarantine)",
    "- T3 one unit per commodity (Stop)",
    "- T4 fact key unique (Stop)",
    "- T5 keys in dimensions (Stop)",
    "- Re-run proof: 4 runs, identical counts and checksums",
    "- CI on every push: 4 unit tests + the pipeline on real samples, twice",
    "- CI: 3 made-up bad rows → all 3 quarantined, run succeeds"], 18)
picture(s, "dash_row_accounting.png", 6.4, 1.5, width=6.4)
picture(s, "ci_run.png", 7.6, 4.3, height=2.8)

# ---------------------------------------------------------------- 8 live demo (2 min)
s = new_slide("Live run",
              "[4:00 to 6:00] Switch to the browser (dashboard already open, see docs/rehearsal.md). "
              "Pipeline tab: run date yesterday, 'use saved raw files' ticked, press Run. The log streams; "
              "the button is disabled; about 3 seconds. Then point at the new run_log row, the row "
              "accounting and the 8 passing tests. If anything fails, show this slide's screenshot and the "
              "terminal command instead.",
              "Pipeline tab → Run, with saved raw files (--skip-extract, no network)")
picture(s, "dash_tests.png", 0.6, 1.8, width=7.0)
text_box(s, 8.0, 1.9, 4.8, 4.5, [
    "What to watch",
    "- the log, live",
    "- a new row in run_log",
    "- row accounting adds up",
    "- 8 test results pass",
    "Fallback: python run_pipeline.py --skip-extract"], 18, bold_first=True)

# ---------------------------------------------------------------- 9 answer (1 min)
s = new_slide("Answer: food prices ×63 since January 2019",
              "[6:00 to 7:00] Answer tab, National. Food ×63.2, the dollar ×59.1, the CPI ×82.2. The dollar "
              "moved first (2020 to 2023); food followed with a lag. Since mid-2023 the dollar is flat and "
              "food still rises 5 to 9% a year. One axis, linear from 0, as the course asks.",
              "National, August 2026, January 2019 = 100")
big_number(s, 0.6, 1.7, "×63.2", "food prices (WFP, chained index)", BLUE)
big_number(s, 0.6, 3.3, "×59.1", "market dollar (LBP per US$)")
big_number(s, 0.6, 4.9, "×82.2", "consumer prices (CPI, all items)")
picture(s, "dash_chart1_indices.png", 4.4, 1.6, width=8.6)

# ---------------------------------------------------------------- 10 governorates (1 min)
s = new_slide("Where: from ×51 in Akkar to ×73 in Beirut",
              "[7:00 to 8:00] Change the governorate filter live: tiles, chart 1 and chart 2 follow. "
              "Akkar ×51.4 lowest, Beirut ×73.0 highest. In dollars, WFP's food prices fell to about half "
              "in 2020 and are back near their 2019 level (×1.07).")
picture(s, "dash_chart2_governorates.png", 0.6, 1.4, width=7.8)
text_box(s, 8.8, 1.6, 4.1, 5, [
    "- The governorate filter drives the tiles, chart 1 and chart 2",
    "- In dollars, food fell to half in 2020 and is back to ×1.07",
    "- CAS's food CPI: ×328. The gap is between the sources: direct price ratios are ×49 to ×97"], 18)

# ---------------------------------------------------------------- 11 problem 1: the peg (1 min)
s = new_slide("Data problem 1: WFP's dollar prices use the official peg",
              "[8:00 to 9:00] price / usdprice is 1,505 every year to 2022: WFP converts at the official "
              "rate. In December 2022 a kg of bread cost US$0.51 at the market rate and US$14.61 at the "
              "official rate. Fix: BR2 computes the dollar price with the market rate of the same market "
              "and month (join J1), and keeps WFP's figure for comparison. The lines meet in 2024.")
picture(s, "dash_chart3_commodity.png", 0.6, 1.4, width=8.0)
text_box(s, 9.0, 1.6, 3.9, 5, [
    "- price ÷ usdprice = 1,505 every year to 2022",
    "- Bread, Dec 2022: US$0.51 at the market rate, US$14.61 at the official rate",
    "- Fix (BR2): dollar price at the market rate of the same market and month"], 18)

# ---------------------------------------------------------------- 12 problem 2: chained index (1 min)
s = new_slide("Data problem 2: the basket changes, so the index is chained",
              "[9:00 to 10:00] Only 10 commodities in January 2019; bread from March 2021; one series per "
              "governorate from June 2023. A fixed 2019 basket would be empty. Options: chained (chosen), "
              "3 lasting commodities, 2021 base. Chained: only month-to-month changes of the same commodity "
              "in the same market, geometric means; appearing or disappearing commodities cause no jump. "
              "Worked example = unit test U3. Limit: no weights, a small downward drift.")
picture(s, "coverage.png", 0.6, 1.4, width=7.6)
text_box(s, 8.6, 1.5, 4.3, 3.2, [
    "Options compared",
    "- A. chained index (chosen)",
    "- B. fixed basket of the 3 that last",
    "- C. 11 staples, base March 2021"], 17, bold_first=True)
text_box(s, 8.6, 4.4, 4.3, 2.4, [
    "Worked example (U3)",
    "price 10.00 → 10.49 → 11.54 → 11.31",
    "index 100 → 104.9 → 115.4 → 113.1"], 17, bold_first=True)

# ---------------------------------------------------------------- 13 limitations
s = new_slide("Limitations",
              "Only if time allows, or for questions.")
text_box(s, 0.6, 1.5, 12, 5, [
    "- Exchange rates are model estimates, the same in every market",
    "- The chained index has no weights and a changing basket; here it drifts downward",
    "- Only 10 commodities in 2019; one series per governorate since June 2023",
    "- Errors at the source (e.g. tomato paste, April 2021) are flagged, not removed",
    "- The gap with CAS's food CPI is documented, not explained"], 20)

# ---------------------------------------------------------------- 14 questions
s = new_slide("Questions", "Open the repository or the code if asked about a specific line.")
text_box(s, 0.6, 2.2, 12, 2, ["github.com/HaydarSlh/food-prices-lebanon",
                              "python run_pipeline.py --run-date YYYY-MM-DD · python -m dashboard.app · pytest -v"],
         20, INK_2, align=PP_ALIGN.LEFT)

OUT.parent.mkdir(parents=True, exist_ok=True)
deck.save(OUT)
print("wrote", OUT, "with", len(deck.slides), "slides")
