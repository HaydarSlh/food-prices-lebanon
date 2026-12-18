"""Generate the DSC 620 project proposal as a .docx.

Run from the project root, after proof_50_records.py has written proof_output.txt:
    pip install python-docx Pillow
    python tools/render_proof.py     # turns the captured output into the two PNGs
    python tools/make_proposal.py    # writes dsc620_proposal.docx
"""
import os
from datetime import date

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

BODY = 9.0
TBL = 8.0

RUN_DATE = date.today().strftime("%d %B %Y")
SHOTS = [
    ("WFP food prices: the record count and the first 50 rows", "proof_source1_wfp.png"),
    ('World Bank: the 52 records and the final "OK" line', "proof_source2_worldbank.png"),
]

ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
MUTED = RGBColor(0x5A, 0x5A, 0x5A)
PLACE = RGBColor(0xB0, 0x30, 0x20)

doc = Document()

for s in doc.sections:
    s.top_margin = s.bottom_margin = Inches(0.6)
    s.left_margin = s.right_margin = Inches(0.7)

normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(BODY)
normal.paragraph_format.space_after = Pt(4)
normal.paragraph_format.line_spacing = 1.0


def para(text="", *, size=BODY, bold=False, italic=False, color=None,
         before=0, after=4, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    if align is not None:
        p.alignment = align
    if text:
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
        if color is not None:
            r.font.color.rgb = color
    return p


def heading(text, n):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(f"{n}.  {text}")
    r.bold = True
    r.font.size = Pt(10)
    r.font.color.rgb = ACCENT
    return p


def rich(p, *parts):
    """parts: (text, bold, italic) tuples appended to an existing paragraph."""
    for text, bold, italic in parts:
        r = p.add_run(text)
        r.bold = bold
        r.italic = italic
        r.font.size = Pt(BODY)
    return p


def shade(cell, hex_fill):
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hex_fill)
    cell._tc.get_or_add_tcPr().append(el)


def placeholder_box(text):
    """A dashed red box marking where a screenshot goes."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(10)
    bdr = OxmlElement("w:pBdr")
    for edge in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "dashed")
        e.set(qn("w:sz"), "8")
        e.set(qn("w:space"), "8")
        e.set(qn("w:color"), "B03020")
        bdr.append(e)
    p._p.get_or_add_pPr().append(bdr)
    r = p.add_run(text)
    r.font.size = Pt(9)
    r.bold = True
    r.font.color.rgb = PLACE
    return p


# --- title ------------------------------------------------------------------
para("Food Prices in Lebanese Markets", size=17, bold=True, color=ACCENT,
     after=1, align=WD_ALIGN_PARAGRAPH.CENTER)
para("DSC 620 - Data Engineering  |  Project Proposal  |  Lebanese American University",
     size=9.0, color=MUTED, after=9, align=WD_ALIGN_PARAGRAPH.CENTER)

# --- 1. team ----------------------------------------------------------------
heading("Team", 1)
rich(para(),
     ("Name: ", True, False), ("Haidar Saleh", False, False),
     ("     LAU ID: ", True, False), ("(not shown: public repository)", False, False),
     ("     Role: ", True, False),
     ("sole member, responsible for extraction, transformation, storage and analysis.", False, False))

# --- 2. question ------------------------------------------------------------
heading("Question and audience", 2)
rich(para(), ("Question. ", True, False),
     ("Since January 2019, how have retail food prices in Lebanese markets moved, and how much of that "
      "movement is explained by national consumer-price inflation and by the fall of the Lebanese pound "
      "against the US dollar?", False, False))
rich(para(), ("Who would ask it. ", True, False),
     ("Primarily a food-security analyst at an agency running cash assistance in Lebanon - WFP or an NGO - "
      "who has to set a transfer value per household and defend it. That amount only holds up if it tracks "
      "what food actually costs in the markets people buy from, which is not the same as the national "
      "inflation figure. Consumer-protection staff at the Ministry of Economy and Trade ask the same "
      "question from the other side: whether retail prices moved further than the currency justifies.",
      False, False))

# --- 3. sources -------------------------------------------------------------
heading("Data sources", 3)

rows = [
    ("Type",
     "Bulk CSV file (40,701 rows x 16 columns), located through the HDX CKAN catalogue API.",
     "REST API returning paginated JSON; two annual indicators for Lebanon."),
    ("URL",
     "Dataset: data.humdata.org/dataset/wfp-food-prices-for-lebanon\n"
     "Metadata: data.humdata.org/api/3/action/package_show?id=wfp-food-prices-for-lebanon",
     "api.worldbank.org/v2/country/LBN/indicator/FP.CPI.TOTL.ZG\n"
     "api.worldbank.org/v2/country/LBN/indicator/PA.NUS.FCRF\n"
     "(both with ?format=json&date=2000:2025)"),
    ("How we access it",
     "Python requests. We call package_show for the dataset's resource list, pick the food-prices CSV "
     "resource, stream the file down, and parse it with pandas while skipping line 2, which holds HXL "
     "tags (#date, #adm1+name) rather than data.",
     "Python requests. The first element of each response is metadata giving the total page count, so the "
     "extractor loops page = 1..n until every page is in, instead of assuming one response holds "
     "everything."),
    ("Key / authentication",
     "None. Public, no registration, no token.",
     "None. Public, no registration, no token."),
    ("How often it changes",
     "HDX metadata declares a 30-day update cycle, and the CSV was last modified 18 Oct 2026. The "
     "extractor stores the resource's last_modified value so a later run can skip the download when "
     "nothing has changed.",
     "The indicators are annual and the World Bank refreshes the database a few times a year, so checking "
     "weekly is more than enough."),
    ("Terms of use",
     "Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO 3.0). Free to reuse and "
     "redistribute with attribution to WFP, which we satisfy by citing WFP and HDX in the report.",
     "World Bank Open Data, Creative Commons Attribution 4.0 (CC BY 4.0). Free to reuse with attribution. "
     "No published rate limit, but the extractor still pauses between requests and backs off on errors."),
    ("Records pulled\n(see section 6)",
     "40,701 price records spanning 2012-08-15 to 2026-08-15, of which 27,863 fall on or after January "
     "2019. 27 markets, 8 governorates, 33 commodities in 8 food categories; retail prices in LBP.",
     "52 records: 26 years x 2 indicators (annual inflation %, and LBP per USD)."),
]

table = doc.add_table(rows=len(rows) + 1, cols=3)
table.style = "Table Grid"
table.alignment = WD_TABLE_ALIGNMENT.CENTER

header = ["", "Source 1 - WFP food prices, Lebanon (via HDX)", "Source 2 - World Bank Indicators API"]
for i, text in enumerate(header):
    c = table.rows[0].cells[i]
    c.text = ""
    r = c.paragraphs[0].add_run(text)
    r.bold = True
    r.font.size = Pt(9)
    r.font.color.rgb = ACCENT
    shade(c, "DCE3EC")

for ri, (label, left, right) in enumerate(rows, start=1):
    cells = table.rows[ri].cells
    cells[0].text = ""
    pg = cells[0].paragraphs[0]
    for j, line in enumerate(label.split("\n")):
        if j:
            pg = cells[0].add_paragraph()
        pg.paragraph_format.space_after = Pt(0)
        r = pg.add_run(line)
        r.bold = True
        r.font.size = Pt(TBL)
    shade(cells[0], "F2F4F7")
    for ci, val in ((1, left), (2, right)):
        cells[ci].text = ""
        pg = cells[ci].paragraphs[0]
        for j, line in enumerate(val.split("\n")):
            if j:
                pg = cells[ci].add_paragraph()
            pg.paragraph_format.space_after = Pt(0)
            r = pg.add_run(line)
            r.font.size = Pt(TBL)

for row in table.rows:
    row.cells[0].width = Inches(1.0)
    row.cells[1].width = Inches(3.1)
    row.cells[2].width = Inches(3.0)

# --- 4. pipeline ------------------------------------------------------------
heading("Pipeline we plan to build", 4)
steps = [
    ("Extract",
     "One module per source under src/extract/, both sharing an HTTP session that sends a descriptive "
     "User-Agent, backs off exponentially on 429 and 5xx responses, and retries a download whose "
     "connection drops part-way through the file, which is what the WFP CSV did on the first real run."),
    ("Keep the raw bytes",
     "Every response is written untouched to data/raw/<source>/<UTC timestamp>_<name>, and one line is "
     "appended to a JSONL manifest recording the source, the exact URL, the time, the record count and "
     "the file. Any figure in the final report can be traced back to the bytes it came from."),
    ("Transform",
     "Normalise dates to months, standardise units to a common basis (per kg, per litre), deflate the LBP "
     "prices by the consumer-price index to get a constant-price series, and flag outliers and missing "
     "market-months rather than silently dropping them. Section 5 explains why we deflate rather than "
     "lean on the dollar prices."),
    ("Load",
     "A tidy table - one row per market x commodity x month - in SQLite, with the World Bank indicators "
     "as a small yearly table joined on year."),
    ("Analyse",
     "A price index per food category, compared against national inflation and the exchange rate to show "
     "how much of the movement each one accounts for."),
]
for name, text in steps:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.left_indent = Inches(0.28)
    rich(p, (f"{name}. ", True, False), (text, False, False))

# --- 5. known data issue ----------------------------------------------------
heading("A data issue we found while testing the extraction", 5)
rich(para(),
     ("Both sources carry the pound at its official peg of 1,507.5 per dollar until 2023, long after the "
      "market rate had passed 15,000. The World Bank indicator reports 1,507.5 through 2022, then 13,875 "
      "for 2023 and 89,500 for 2024-25, and WFP's own usdprice column divides by that same peg - so its "
      "dollar prices for 2020-22 understate the crisis by roughly a factor of ten. We therefore treat the "
      "dollar figures as unusable for those years, run the analysis on LBP prices deflated by the "
      "consumer-price index, and keep the official rate as its own series rather than a conversion factor.",
      False, False))

# --- 6. proof ---------------------------------------------------------------
# The heading, its intro and the first caption are glued to the first image so the
# whole proof block moves to the next page together instead of leaving a stub behind.
proof_head = heading("Proof: 50+ real records pulled by our own code", 6)
proof_head.paragraph_format.keep_with_next = True
proof_intro = para()
proof_intro.paragraph_format.keep_with_next = True
rich(proof_intro, ("Both sources were pulled with the code in this project by running ", False, False),
     ("python proof_50_records.py", True, False),
     (" on {run_date}. The pages that follow are that run: the WFP price records, then the World Bank "
      "records and the closing check.".format(run_date=RUN_DATE), False, False))

for n, (caption, path) in enumerate(SHOTS, start=1):
    if n > 1:  # the first image follows the heading above; later ones start a fresh page
        doc.add_page_break()
    cap = rich(para(before=0, after=3), (f"Source {n} - {caption}", True, False))
    cap.paragraph_format.keep_with_next = True
    if path and os.path.exists(path):
        doc.add_picture(path, width=Inches(7.0))
    else:
        placeholder_box(f"[ PASTE SCREENSHOT {n} HERE - {caption} ]")

doc.save("dsc620_proposal.docx")
print("wrote dsc620_proposal.docx")
