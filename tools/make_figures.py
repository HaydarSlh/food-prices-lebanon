"""Make the generated figures of the README and the report (docs/report/figures/).

Run from the project root, after a pipeline run (it reads the warehouse) and with the GitHub CLI
logged in (it reads one CI run):
    pip install -r tools/requirements.txt
    python tools/make_figures.py [CI run id]      (--star-only: redraw only star_schema.png;
                                                   --report-only: redraw only the report_*.png files)

- coverage.png: how many food commodities WFP priced each month (decision record 3.4: why the
  food index is chained);
- ci_run.png: the steps of one green CI run, drawn like a terminal (like the proposal's proof);
- star_schema.png: the warehouse tables, their keys and the grain. The column lists come from
  src/load/star.py (TABLE_COLUMNS), the same lists publish() checks, so the drawing matches the code.
- report_*.png: the same coverage chart and star schema in the report's green and amber, plus the
  report's architecture diagram and cover picture (colours: tools/report_style.py).

The dashboard screenshots in the same folder were taken from the running dashboard
(python -m dashboard.app), 1160 px wide at 2x, one card per figure.
"""
import json
import subprocess
import sys
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")                      # draw to files, no window
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so "src" can be imported
from src.load.star import TABLE_COLUMNS
from report_style import AMBER, AMBER_LIGHT, GREEN, GREEN_LIGHT, GREEN_MID

DB = "data/warehouse/food_prices.duckdb"
OUT = Path("docs/report/figures")
RUN_IDS = [a for a in sys.argv[1:] if not a.startswith("--")]   # the CI run id, if one is given
CI_RUN = RUN_IDS[0] if RUN_IDS else "47663241181"                # PR #6, with the quarantine check

BLUE, INK, INK_2, GRID, AXIS = "#257de0", "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def coverage_chart(file: str = "coverage.png", colour: str = BLUE) -> None:
    """Food commodities priced per month, 2012 to the latest month, with three events marked."""
    con = duckdb.connect(DB, read_only=True)
    df = con.execute("""
        SELECT d.month_start AS month, count(DISTINCT f.commodity_key) AS commodities
        FROM fact_price AS f JOIN dim_date AS d USING (date_key)
        GROUP BY d.month_start ORDER BY d.month_start
    """).df()
    con.close()

    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=200)
    ax.plot(df["month"], df["commodities"], color=colour, linewidth=2)
    ax.set_ylim(0, 30)
    ax.set_ylabel("Food commodities priced", color=INK_2)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK_2, length=0)

    # the three moments that decide the index method (values read from the same data)
    by_month = df.set_index(df["month"].dt.strftime("%Y-%m"))["commodities"]
    # (month, label, where the label goes, in points from the dot: right, up)
    events = [("2019-01", "January 2019 (base):\n{} commodities", (0, 18)),
              ("2021-03", "March 2021: bread, rice,\nsugar, flour start ({})", (-95, -2)),
              ("2023-06", "June 2023: 8 governorate\nseries ({} commodities)", (60, -46))]
    for month, text, offset in events:
        x = df.loc[df["month"].dt.strftime("%Y-%m") == month, "month"].iloc[0]
        y = by_month[month]
        ax.plot([x], [y], "o", color=colour, markersize=6, markeredgecolor="white", markeredgewidth=2)
        ax.annotate(text.format(y), (x, y), xytext=offset, textcoords="offset points",
                    ha="center", va="center", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / file)
    plt.close(fig)
    print(file, len(df), "months")


def ci_run_image() -> None:
    """The steps of one CI run and their result, as a terminal-style PNG."""
    run = json.loads(subprocess.run(
        ["gh", "run", "view", CI_RUN, "--json", "displayTitle,headBranch,event,conclusion,createdAt,jobs,url"],
        capture_output=True, text=True, check=True).stdout)
    job = run["jobs"][0]
    lines = [f"GitHub Actions, workflow CI, run {CI_RUN}",
             f"branch {run['headBranch']} ({run['event']}), {run['createdAt'][:16].replace('T', ' ')} UTC",
             f"commit: {run['displayTitle']}", "",
             f"job {job['name']}: {job['conclusion']}"]
    for step in job["steps"]:
        mark = "ok  " if step["conclusion"] == "success" else "FAIL"   # Consolas has no tick mark
        lines.append(f"  {mark} {step['name']}")
    lines += ["", f"conclusion: {run['conclusion'].upper()}"]

    font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 30)
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    pad, line_height = 34, 40
    width = int(max(probe.textlength(line, font=font) for line in lines)) + 2 * pad
    img = Image.new("RGB", (width, line_height * len(lines) + 2 * pad), (24, 24, 27))
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        colour = (134, 239, 172) if (line.startswith("  ok") or "SUCCESS" in line) else (228, 228, 231)
        draw.text((pad, pad + i * line_height), line, font=font, fill=colour)
    img.save(OUT / "ci_run.png")
    print("ci_run.png", run["conclusion"])


ROW = 2.4                                   # height of one column line, in drawing units


def draw_table(ax, name: str, x: float, top: float, width: float, n_rows: int,
               keys: dict, header_colour: str, header_ink: str) -> dict:
    """One table as a box: a header (name and row count) and one line per column.
    keys maps a column to "PK", "FK" or "key"; those columns are written in bold.
    Returns the y of the middle of each column line (to attach the relationship lines)."""
    columns = TABLE_COLUMNS[name]
    height = ROW * (len(columns) + 1)
    ax.add_patch(plt.Rectangle((x, top - height), width, height, facecolor="white",
                               edgecolor=AXIS, linewidth=1))
    ax.add_patch(plt.Rectangle((x, top - ROW), width, ROW, facecolor=header_colour,
                               edgecolor=AXIS, linewidth=1))
    ax.text(x + 0.8, top - ROW / 2, name, va="center", fontsize=10.5, fontweight="bold", color=header_ink)
    ax.text(x + width - 0.8, top - ROW / 2, f"{n_rows:,} rows", va="center", ha="right",
            fontsize=9, color=header_ink)
    middles = {}
    for i, column in enumerate(columns):
        y = top - ROW * (i + 1.5)
        middles[column] = y
        bold = column in keys
        ax.text(x + 0.8, y, column, va="center", fontsize=9.5, color=INK,
                fontweight="bold" if bold else "normal")
        if bold:
            ax.text(x + width - 0.8, y, keys[column], va="center", ha="right", fontsize=8.5, color=INK_2)
    return middles


def link(ax, x_many: float, y_many: float, x_one: float, y_one: float) -> None:
    """A relationship line: many fact rows ("N" end) point to one dimension row ("1" end)."""
    mid = (x_many + x_one) / 2
    ax.plot([x_many, mid, mid, x_one], [y_many, y_many, y_one, y_one], color=INK_2, linewidth=1.2)
    step = 1.0 if x_one > x_many else -1.0          # the labels sit just outside each box
    ax.text(x_many + step, y_many + 0.9, "N", ha="center", fontsize=8.5, color=INK_2)
    ax.text(x_one - step, y_one + 0.9, "1", ha="center", fontsize=8.5, color=INK_2)


def star_schema(file: str = "star_schema.png", fact_colour: str = BLUE,
                dim_colour: str = "#f2f2f2", mart_colour: str = "#fde3d6",
                size: tuple = (14, 5.9)) -> None:
    """The star schema: fact_price in the middle, its three dimensions, and the two marts."""
    con = duckdb.connect(DB, read_only=True)
    n = {name: con.execute(f"SELECT count(*) FROM {name}").fetchone()[0] for name in TABLE_COLUMNS}
    con.close()

    fig, ax = plt.subplots(figsize=size, dpi=200)
    ax.set_xlim(0, 140)
    ax.set_ylim(7, 66)
    ax.axis("off")

    ax.text(1, 63.5, "Grain of fact_price: one retail price per market, commodity and month",
            fontsize=13, fontweight="bold", color=INK)
    ax.text(1, 60.6, "Keys are surrogate integers numbered 1, 2, 3, ... in WFP id order; "
            "date_key = YYYYMM (201901 = January 2019). Row counts: run 2026-12-01.",
            fontsize=9.5, color=INK_2)

    market = draw_table(ax, "dim_market", 2, 56, 25, n["dim_market"], {"market_key": "PK"}, dim_colour, INK)
    commodity = draw_table(ax, "dim_commodity", 2, 33, 25, n["dim_commodity"],
                           {"commodity_key": "PK"}, dim_colour, INK)
    fact = draw_table(ax, "fact_price", 36, 52, 29, n["fact_price"],
                      {"date_key": "FK", "market_key": "FK", "commodity_key": "FK"}, fact_colour, "white")
    date = draw_table(ax, "dim_date", 74, 52, 25, n["dim_date"], {"date_key": "PK"}, dim_colour, INK)

    link(ax, 36, fact["market_key"], 27, market["market_key"])
    link(ax, 36, fact["commodity_key"], 27, commodity["commodity_key"])
    link(ax, 65, fact["date_key"], 74, date["date_key"])

    # the marts: pre-computed answers for the dashboard, built from the fact and dim_date
    ax.plot([101.5, 101.5], [12, 57], color=AXIS, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(104.5, 55.5, "Marts (read by the dashboard)", fontsize=10.5, fontweight="bold", color=INK)
    draw_table(ax, "mart_food_index", 104.5, 53, 35, n["mart_food_index"],
               {"scope": "key", "month": "key"}, mart_colour, INK)
    ax.text(104.5, 37.2, "BR4: chained All-food index, per scope\n(National + 8 governorates) and month",
            fontsize=8.5, color=INK_2, va="top")
    draw_table(ax, "mart_commodity_price", 104.5, 30, 35, n["mart_commodity_price"],
               {"commodity": "key", "month": "key"}, mart_colour, INK)
    ax.text(104.5, 14.2, "BR5: median dollar price over markets,\nper commodity and month",
            fontsize=8.5, color=INK_2, va="top")

    ax.text(1, 9, "PK = primary key, FK = foreign key (data test T4: the three FKs together are unique; "
            "T5: every FK is found in its dimension).", fontsize=9, color=INK_2)
    fig.savefig(OUT / file, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(file, n)


# ---------------------------------------------------------------- pictures only the report uses
def step_box(ax, x: float, y: float, title: str, lines: list[str], fill: str, ink: str) -> None:
    """One step of the architecture diagram: a title and a few lines. (x, y) = bottom left corner."""
    ax.add_patch(plt.Rectangle((x, y), 37, 27, facecolor=fill, edgecolor="none"))
    ax.text(x + 2, y + 23, title, fontsize=11.5, fontweight="bold", color=ink, va="center")
    ax.text(x + 2, y + 19.3, "\n".join(lines), fontsize=8.9, color=ink, va="top", linespacing=1.35)


def arrow(ax, start: tuple, end: tuple, colour: str = INK_2) -> None:
    ax.annotate("", xy=end, xytext=start,
                arrowprops={"arrowstyle": "-|>", "color": colour, "linewidth": 1.6, "shrinkA": 0, "shrinkB": 0})


def architecture() -> None:
    """The pipeline in two rows: sources to joins (left to right), then publish to dashboard (back)."""
    fig, ax = plt.subplots(figsize=(9.6, 4.7), dpi=200)
    ax.set_xlim(0, 169)
    ax.set_ylim(0, 74)
    ax.axis("off")
    COLUMN = [1, 44, 87, 130]                       # left edge of the four columns
    TOP, BOTTOM = 41, 4                             # bottom edge of the boxes in each row

    step_box(ax, COLUMN[0], TOP, "4 sources", ["WFP food prices (CSV)", "WB exchange rates (CSV)",
             "World Bank API (JSON)", "IMF CPI API (XML)"], GREEN_LIGHT, INK)
    step_box(ax, COLUMN[1], TOP, "Extract", ["raw files, never edited", "one folder per run date",
             "manifest with SHA-256", "retries, unchanged check"], GREEN, "white")
    step_box(ax, COLUMN[2], TOP, "Stage and test", ["6 cleaning steps each", "T1 record counts",
             "T2 usable price", "T3 one standard unit"], GREEN, "white")
    step_box(ax, COLUMN[3], TOP, "Joins and rules", ["J1 exchange rate, J2 CPI", "BR1 to BR3 unit prices",
             "BR4 chained food index", "BR5 median prices"], GREEN, "white")
    step_box(ax, COLUMN[3], BOTTOM, "Publish", ["T4 fact key is unique", "T5 keys in dimensions",
             "size guard (95%)", "replace in 1 transaction"], GREEN, "white")
    step_box(ax, COLUMN[2], BOTTOM, "DuckDB warehouse", ["1 fact, 3 dimensions", "2 marts",
             "run log, test results,", "quarantine"], GREEN_MID, "white")
    step_box(ax, COLUMN[1], BOTTOM, "Dashboard", ["Dash, read-only", "Answer tab", "Pipeline tab",
             "Run button"], GREEN_MID, "white")
    step_box(ax, COLUMN[0], BOTTOM, "run_pipeline.py", ["for one run date:", "runs the 4 dark steps",
             "writes the log", "exit code 1 on failure"], AMBER_LIGHT, INK)

    top_middle, bottom_middle = TOP + 13.5, BOTTOM + 13.5
    for left, right in zip(COLUMN, COLUMN[1:]):
        arrow(ax, (left + 37, top_middle), (right, top_middle))
    arrow(ax, (COLUMN[3] + 18.5, TOP), (COLUMN[3] + 18.5, BOTTOM + 27))
    arrow(ax, (COLUMN[3], bottom_middle), (COLUMN[2] + 37, bottom_middle))
    arrow(ax, (COLUMN[2], bottom_middle), (COLUMN[1] + 37, bottom_middle))
    arrow(ax, (COLUMN[1], bottom_middle), (COLUMN[0] + 37, bottom_middle), AMBER)   # the Run button

    # the dashed line goes around the four steps that run_pipeline.py runs (an L shape)
    ax.plot([41, 168.5, 168.5, 127, 127, 41, 41], [70.5, 70.5, 1.5, 1.5, 38, 38, 70.5],
            color=AMBER, linewidth=1.5, linestyle=(0, (4, 3)))
    ax.text(41, 72.6, "run by run_pipeline.py", fontsize=9.5, color=INK, va="center")
    fig.savefig(OUT / "report_architecture.png", bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print("report_architecture.png")


def cover() -> None:
    """The cover's green block. The bars are real data: the national food index, one bar per month."""
    con = duckdb.connect(DB, read_only=True)
    index = [row[0] for row in con.execute(
        "SELECT food_index FROM mart_food_index WHERE scope = 'National' ORDER BY month").fetchall()]
    con.close()

    fig = plt.figure(figsize=(8.27, 4.7), dpi=220, facecolor=GREEN)        # the full width of an A4 page
    ax = fig.add_axes([0.40, 0.025, 0.60, 0.80])                           # right part, above the strip
    ax.bar(range(len(index)), index, width=0.62, color=[GREEN_MID] * (len(index) - 1) + [AMBER])
    ax.set_xlim(-1, len(index) + 1)
    ax.axis("off")
    strip = fig.add_axes([0, 0, 1, 0.025])                                 # the amber strip under it
    strip.set_facecolor(AMBER)
    strip.set_xticks([]), strip.set_yticks([])
    for side in strip.spines.values():
        side.set_visible(False)
    fig.savefig(OUT / "report_cover.png", facecolor=GREEN)
    plt.close(fig)
    print("report_cover.png", len(index), "bars")


def report_figures() -> None:
    """The pictures in the report's colours and font."""
    with plt.rc_context({"font.family": "Segoe UI"}):
        coverage_chart("report_coverage.png", GREEN)
        star_schema("report_star_schema.png", GREEN, GREEN_LIGHT, AMBER_LIGHT, size=(13, 5.6))
        architecture()
        cover()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if "--report-only" in sys.argv:            # redraw only the report's pictures (no CI run needed)
        report_figures()
        sys.exit()
    star_schema()
    if "--star-only" in sys.argv:              # redraw only the diagram (no CI run needed)
        sys.exit()
    coverage_chart()
    report_figures()
    ci_run_image()
