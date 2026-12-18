"""The look of the report: colours, fonts and the building blocks that make_report.py uses.

make_report.py holds the content (the words and numbers); this file holds only the design:
a green cover, numbered headings, tables with a green header, amber note boxes, and a header and
footer on every page. Change a colour or a font here and the whole report follows.

python-docx has no function for some Word features (cell colours, borders, page-number fields,
a picture behind the text). For those, the small xml() helper below writes Word's own XML.
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FIG = Path("docs/report/figures")

# ---------------------------------------------------------------- colours and fonts
GREEN, GREEN_MID, GREEN_LIGHT = "#1e4632", "#4f7f63", "#e9f0ea"     # dark, middle, light
AMBER, AMBER_LIGHT = "#c9822b", "#fcf3e4"
AMBER_TEXT = "#9a5b12"                      # darker amber: readable as text on white
INK, MUTED, RULE = "#22262a", "#666c70", "#cfd6d1"
SANS, SERIF, MONO = "Segoe UI", "Cambria", "Consolas"
SANS_BOLD = "Segoe UI Semibold"
BODY, SMALL = 10.5, 9                       # font sizes, in points
TEXT_WIDTH = 16.6                           # cm between the left and right margins (A4)


def rgb(hex_colour: str) -> RGBColor:
    return RGBColor.from_string(hex_colour.lstrip("#").upper())


def xml(tag: str, **attributes) -> OxmlElement:
    """One Word XML element, e.g. xml("w:shd", fill="1E4632") gives <w:shd w:fill="1E4632"/>."""
    element = OxmlElement(tag)
    for name, value in attributes.items():
        element.set(qn(f"w:{name}"), str(value).lstrip("#"))
    return element


def set_font(target, name: str, size: float, colour: str = INK) -> None:
    """Font, size and colour of a run or of a style."""
    target.font.name = name
    target.font.size = Pt(size)
    target.font.color.rgb = rgb(colour)
    fonts = target._element.get_or_add_rPr().get_or_add_rFonts()
    for theme in ["asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"]:   # else Word's theme font wins
        fonts.attrib.pop(qn(f"w:{theme}"), None)


# ---------------------------------------------------------------- the document and its styles
doc = Document()
page = doc.sections[0]
page.page_height, page.page_width = Cm(29.7), Cm(21.0)                # A4
page.left_margin = page.right_margin = Cm(2.2)
page.top_margin, page.bottom_margin = Cm(2.3), Cm(2.1)
page.header_distance, page.footer_distance = Cm(1.1), Cm(1.0)

normal = doc.styles["Normal"]
set_font(normal, SERIF, BODY)
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.1

for level, size, before, after in [(1, 19, 24, 9), (2, 11.5, 11, 4)]:
    style = doc.styles[f"Heading {level}"]
    set_font(style, SANS_BOLD, size, GREEN)
    style.font.bold = False                                           # the font is already semibold
    style.paragraph_format.space_before, style.paragraph_format.space_after = Pt(before), Pt(after)
    style.paragraph_format.keep_with_next = True                      # never alone at a page's end

for level, font, size, left in [(1, SANS_BOLD, 10, 0), (2, SERIF, 10, 0.8)]:    # lines of the contents
    style = doc.styles.add_style(f"toc {level}", 1, builtin=True)     # 1 = paragraph style
    style.base_style = normal
    set_font(style, font, size, GREEN if level == 1 else INK)
    style.paragraph_format.left_indent = Cm(left)
    style.paragraph_format.space_before = Pt(5 if level == 1 else 0)
    style.paragraph_format.space_after = Pt(1)
    style.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)


# ---------------------------------------------------------------- text
def add_runs(p, text: str, size: float = BODY, colour: str = INK, lead: bool = True) -> None:
    """Add text to a paragraph; **bold** and `code` parts are formatted.
    Bold words that open the paragraph become a small green heading (lead=False switches it off)."""
    for i, part in enumerate(re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text)):
        if part.startswith("**"):
            opens = lead and not p.text
            run = p.add_run(part[2:-2])
            set_font(run, SANS_BOLD if opens else SERIF, size - 0.5 if opens else size,
                     GREEN if opens else colour)
            run.bold = not opens
        elif part.startswith("`"):
            run = p.add_run(part[1:-1])
            set_font(run, MONO, size - 1, colour)
            run._element.rPr.append(xml("w:noProof"))                 # no red underline in Word
        elif part:
            set_font(p.add_run(part), SERIF, size, colour)


def para(text: str, size: float = BODY, colour: str = INK, after: float = 6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(after)
    add_runs(p, text, size, colour)
    return p


def label(text: str, font: str = SANS_BOLD, size: float = 8, colour: str = AMBER_TEXT,
          before: float = 0, after: float = 2):
    """A line of sans-serif text outside the body: cover lines and captions use it."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(before), Pt(after)
    p.paragraph_format.line_spacing = 1.0
    set_font(p.add_run(text), font, size, colour)
    return p


def bullets(items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(3)
        add_runs(p, item)
    p.paragraph_format.space_after = Pt(8)                            # more space after the last one


def border(p, side: str, colour: str = RULE, space: int = 4, size: int = 6) -> None:
    """A thin line above ("top") or below ("bottom") a paragraph; size is in eighths of a point."""
    borders = xml("w:pBdr")
    borders.append(xml(f"w:{side}", val="single", sz=size, space=space, color=colour))
    p._p.get_or_add_pPr().insert_element_before(
        borders, "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:spacing", "w:ind", "w:jc", "w:rPr")


def heading(number: str, text: str) -> None:
    """A numbered heading: "3" is a section, "3.1" a subsection. Word's own heading styles are used,
    so the contents page and the running header can find them."""
    level = 2 if "." in number else 1
    p = doc.add_paragraph(style=f"Heading {level}")
    set_font(p.add_run(number), SANS if level == 1 else SANS_BOLD, 19 if level == 1 else 11.5, AMBER_TEXT)
    p.add_run("\u2002" + text)                  # a wide space (a tab would break the running header)
    if level == 1:
        border(p, "bottom")


# ---------------------------------------------------------------- tables and boxes
def shade(cell, colour: str) -> None:
    """Background colour of a table cell."""
    cell._tc.get_or_add_tcPr().append(xml("w:shd", val="clear", fill=colour))


def cell_line(cell, text: str, size: float = SMALL, colour: str = INK, after: float = 0, new: bool = False):
    """Write one paragraph in a cell: its first one, or a new one under it."""
    p = cell.add_paragraph() if new else cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.05
    add_runs(p, text, size, colour, lead=False)
    return p


def set_up_table(t, widths_cm: list[float], padding_cm: tuple[float, float], borders: dict) -> None:
    """Fixed column widths, space inside the cells (top/bottom, left/right), and the border lines."""
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for column, width in zip(t.columns, widths_cm):
        column.width = Cm(width)
        for cell in column.cells:
            cell.width = Cm(width)
    lines, margins = xml("w:tblBorders"), xml("w:tblCellMar")
    for side in ["top", "left", "bottom", "right"]:
        if side in borders:
            colour, size = borders[side]
            lines.append(xml(f"w:{side}", val="single", sz=size, space=0, color=colour))
        space = padding_cm[0] if side in ("top", "bottom") else padding_cm[1]
        margins.append(xml(f"w:{side}", w=int(space * 567), type="dxa"))           # 567 twips = 1 cm
    properties = t._tbl.tblPr
    properties.insert_element_before(lines, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")
    properties.insert_element_before(margins, "w:tblLook")
    for row in t.rows:
        row._tr.get_or_add_trPr().append(xml("w:cantSplit"))                       # no row over two pages


def gap(points: float = 8) -> None:
    """An empty line of a fixed height, after a table (Word tables have no "space after")."""
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = Pt(points)


counts = {"Table": 0, "Figure": 0}          # the captions are numbered in the order of the text


def caption(kind: str, text: str, after: float):
    """ "Table 1" or "Figure 1" in green, then the caption."""
    counts[kind] += 1
    p = label(f"{kind} {counts[kind]}  ", size=8.5, colour=GREEN, after=after)
    add_runs(p, text, SMALL, MUTED, lead=False)
    return p


def table(title: str, header: list[str], rows: list[list[str]], widths_cm: list[float],
          right: tuple = ()) -> None:
    """A table with its caption above, a green header row and every second row tinted.
    right = the columns of numbers, aligned on the right."""
    caption("Table", title, after=4).paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    for r, texts in enumerate([header] + rows):
        for c, text in enumerate(texts):
            cell = t.cell(r, c)
            if r == 0:
                set_font(cell.paragraphs[0].add_run(text), SANS_BOLD, 8.5, "#ffffff")
                cell.paragraphs[0].paragraph_format.space_after = Pt(0)
                shade(cell, GREEN)
            else:
                cell_line(cell, f"**{text}**" if c == 0 and "`" not in text and text else text)
                if r % 2 == 0:
                    shade(cell, GREEN_LIGHT)
            if c in right:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if r < min(2, len(rows)):                                 # the header stays with row 1
                cell.paragraphs[0].paragraph_format.keep_with_next = True
    set_up_table(t, widths_cm, (0.07, 0.18), {"bottom": (GREEN, 8)})
    t.rows[0]._tr.get_or_add_trPr().append(xml("w:tblHeader"))        # repeated if the table splits
    gap(12)


def note(title: str, text: str) -> None:
    """A light amber box with a thick amber line on its left: a result or decision to remember."""
    t = doc.add_table(rows=1, cols=1)
    cell = t.cell(0, 0)
    set_font(cell.paragraphs[0].add_run(title), SANS_BOLD, 9.5, AMBER_TEXT)
    cell.paragraphs[0].paragraph_format.space_after = Pt(2)
    cell.paragraphs[0].paragraph_format.keep_with_next = True
    cell_line(cell, text, 10, new=True)
    shade(cell, AMBER_LIGHT)
    set_up_table(t, [TEXT_WIDTH], (0.2, 0.35), {"left": (AMBER, 36)})
    gap(6)


def panel(title: str, text: str) -> None:
    """A box with a green title bar, for the project's question."""
    t = doc.add_table(rows=2, cols=1)
    set_font(t.cell(0, 0).paragraphs[0].add_run(title), SANS_BOLD, 9, "#ffffff")
    t.cell(0, 0).paragraphs[0].paragraph_format.space_after = Pt(0)
    t.cell(0, 0).paragraphs[0].paragraph_format.keep_with_next = True
    shade(t.cell(0, 0), GREEN)
    cell_line(t.cell(1, 0), text, 11)
    set_up_table(t, [TEXT_WIDTH], (0.14, 0.35), {side: (GREEN, 6) for side in ["top", "left", "bottom", "right"]})
    gap(12)


# ---------------------------------------------------------------- pictures
def figure(name: str, text: str, width_cm: float = TEXT_WIDTH, frame: bool = False) -> None:
    """A picture from docs/report/figures with a numbered caption under it.
    frame=True draws a thin line around it (the dashboard screenshots are white on white)."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(4), Pt(4)
    p.paragraph_format.keep_with_next = True                          # picture and caption together
    picture = p.add_run().add_picture(str(FIG / name), width=Cm(width_cm))
    picture._inline.docPr.set("descr", re.sub(r"[*`]", "", text))     # text for screen readers
    if frame:
        line, fill, colour = (OxmlElement(tag) for tag in ["a:ln", "a:solidFill", "a:srgbClr"])
        colour.set("val", RULE.lstrip("#"))
        fill.append(colour)
        line.append(fill)
        line.set("w", "6350")                                         # 6350 EMU = 0.5 point
        picture._inline.graphic.graphicData.pic.spPr.append(line)
    p = caption("Figure", text, after=12)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.left_indent = p.paragraph_format.right_indent = Cm(1.2)


def picture_behind_text(p, path: Path, width_cm: float) -> None:
    """Put a picture at the top left corner of the page, behind the text (the cover's green block).
    python-docx only makes pictures that sit in the line of text, so its XML is changed to "anchored"."""
    inline = p.add_run().add_picture(str(path), width=Cm(width_cm))._inline
    anchor = OxmlElement("wp:anchor")
    for name, value in {"distT": 0, "distB": 0, "distL": 0, "distR": 0, "simplePos": 0, "relativeHeight": 1,
                        "behindDoc": 1, "locked": 0, "layoutInCell": 1, "allowOverlap": 1}.items():
        anchor.set(name, str(value))
    simple = OxmlElement("wp:simplePos")
    simple.set("x", "0"), simple.set("y", "0")
    anchor.append(simple)
    for tag in ["wp:positionH", "wp:positionV"]:                      # 0 from the left, 0 from the top
        position, offset = OxmlElement(tag), OxmlElement("wp:posOffset")
        position.set("relativeFrom", "page")
        offset.text = "0"
        position.append(offset)
        anchor.append(position)
    children = list(inline)                                           # size, (effects), name, picture
    anchor.append(children[0])
    anchor.append(OxmlElement("wp:wrapNone"))
    for child in children[1:]:
        anchor.append(child)
    inline.getparent().replace(inline, anchor)


# ---------------------------------------------------------------- fields, header, footer, sections
def add_field(p, code: str, font: str, size: float, colour: str) -> None:
    """A Word field: text that Word computes itself, such as PAGE (the page number)."""
    for kind in ["begin", "code", "separate", "result", "end"]:
        run = p.add_run("–" if kind == "result" else "")
        set_font(run, font, size, colour)
        if kind == "code":
            instruction = xml("w:instrText")
            instruction.set(qn("xml:space"), "preserve")
            instruction.text = f" {code} "
            run._r.append(instruction)
        elif kind != "result":
            run._r.append(xml("w:fldChar", fldCharType=kind))


def two_sided_line(p, left: str) -> None:
    """Empty the paragraph and write small text on the left; what is added next goes to the right."""
    p.text = ""
    p.style = normal
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    set_font(p.add_run(left + "\t"), SANS, 8, MUTED)


def new_section(number_format: str, header_left: str, footer_left: str):
    """Start a new page with its own numbering ("lowerRoman" i, ii or "decimal" 1, 2) and the running
    header (report title, current section) and footer (course, page number)."""
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.header.is_linked_to_previous = section.footer.is_linked_to_previous = False
    section._sectPr.append(xml("w:pgNumType", fmt=number_format, start=1))
    p = section.header.paragraphs[0]
    two_sided_line(p, header_left)
    if number_format == "decimal":                                    # the section the page belongs to
        add_field(p, 'STYLEREF "Heading 1"', SANS, 8, MUTED)
    p = section.footer.paragraphs[0]
    two_sided_line(p, footer_left)
    add_field(p, "PAGE", SANS_BOLD, 9, GREEN)
    border(p, "top", space=6)
    return section


def contents() -> None:
    """The table of contents. Word fills it in when tools/export_pdf.ps1 updates the fields."""
    p = doc.add_paragraph()
    add_field(p, 'TOC \\o "1-2" \\h \\z', SERIF, 10, INK)
