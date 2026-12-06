"""Make the two generated figures of the report and slides (docs/report/figures/).

Run from the project root, after a pipeline run (it reads the warehouse) and with the GitHub CLI
logged in (it reads one CI run):
    pip install -r tools/requirements.txt
    python tools/make_figures.py [CI run id]      (or --star-only: redraw only star_schema.png)

- coverage.png: how many food commodities WFP priced each month (decision record 3.4: why the
  food index is chained);
- ci_run.png: the steps of one green CI run, drawn like a terminal (like the proposal's proof);
- star_schema.png: the warehouse tables, their keys and the grain. The column lists come from
  src/load/star.py (TABLE_COLUMNS), the same lists publish() checks, so the drawing matches the code.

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

DB ="data/warehouse/food_prices.duckdb"
OUT = Path("docs/report/figures")
RUN_IDS = [a for a in sys.argv[1:] if not a.startswith("--")]   # the CI run id, if one is given
CI_RUN = RUN_IDS[0] if RUN_IDS else "47663241181"                # PR #6, with the quarantine check

BLUE, INK, INK_2, GRID, AXIS = "#257de0", "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def coverage_chart() -> None:
    """Food commodities priced per month, 2012 to the latest month, with three events marked."""
    con = duckdb.connect(DB, read_only=True)
    df = con.execute("""
        SELECT d.month_start AS month, count(DISTINCT f.commodity_key) AS commodities
        FROM fact_price AS f JOIN dim_date AS d USING (date_key)
        GROUP BY d.month_start ORDER BY d.month_start
    """).df()
    con.close()

    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=200)
    ax.plot(df["month"], df["commodities"], color=BLUE, linewidth=2)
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
        ax.plot([x], [y], "o", color=BLUE, markersize=6, markeredgecolor="white", markeredgewidth=2)
        ax.annotate(text.format(y), (x, y), xytext=offset, textcoords="offset points",
                    ha="center", va="center", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "coverage.png")
    print("coverage.png", len(df), "months")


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


def star_schema() -> None:
    """The star schema: fact_price in the middle, its three dimensions, and the two marts."""
    con = duckdb.connect(DB, read_only=True)
    n = {name: con.execute(f"SELECT count(*) FROM {name}").fetchone()[0] for name in TABLE_COLUMNS}
    con.close()

    fig, ax = plt.subplots(figsize=(14, 6.6), dpi=200)
    ax.set_xlim(0, 140)
    ax.set_ylim(0, 66)
    ax.axis("off")
    LIGHT, ORANGE_LIGHT = "#f2f2f2", "#fde3d6"

    ax.text(1, 63.5, "Grain of fact_price: one retail price per market, commodity and month",
            fontsize=13, fontweight="bold", color=INK)
    ax.text(1, 60.6, "Keys are surrogate integers numbered 1, 2, 3, ... in WFP id order; "
            "date_key = YYYYMM (201901 = January 2019). Row counts: run 2026-12-01.",
            fontsize=9.5, color=INK_2)

    market = draw_table(ax, "dim_market", 2, 56, 25, n["dim_market"], {"market_key": "PK"}, LIGHT, INK)
    commodity = draw_table(ax, "dim_commodity", 2, 33, 25, n["dim_commodity"],
                           {"commodity_key": "PK"}, LIGHT, INK)
    fact = draw_table(ax, "fact_price", 36, 52, 29, n["fact_price"],
                      {"date_key": "FK", "market_key": "FK", "commodity_key": "FK"}, BLUE, "white")
    date = draw_table(ax, "dim_date", 74, 52, 25, n["dim_date"], {"date_key": "PK"}, LIGHT, INK)

    link(ax, 36, fact["market_key"], 27, market["market_key"])
    link(ax, 36, fact["commodity_key"], 27, commodity["commodity_key"])
    link(ax, 65, fact["date_key"], 74, date["date_key"])

    # the marts: pre-computed answers for the dashboard, built from the fact and dim_date
    ax.plot([101.5, 101.5], [6, 57], color=AXIS, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(104.5, 55.5, "Marts (read by the dashboard)", fontsize=10.5, fontweight="bold", color=INK)
    draw_table(ax, "mart_food_index", 104.5, 53, 35, n["mart_food_index"],
               {"scope": "key", "month": "key"}, ORANGE_LIGHT, INK)
    ax.text(104.5, 37.2, "BR4: chained All-food index, per scope\n(National + 8 governorates) and month",
            fontsize=8.5, color=INK_2, va="top")
    draw_table(ax, "mart_commodity_price", 104.5, 30, 35, n["mart_commodity_price"],
               {"commodity": "key", "month": "key"}, ORANGE_LIGHT, INK)
    ax.text(104.5, 14.2, "BR5: median dollar price over markets,\nper commodity and month",
            fontsize=8.5, color=INK_2, va="top")

    ax.text(1, 2, "PK = primary key, FK = foreign key (data test T4: the three FKs together are unique; "
            "T5: every FK is found in its dimension).", fontsize=9, color=INK_2)
    fig.savefig(OUT / "star_schema.png", bbox_inches="tight", pad_inches=0.15)
    print("star_schema.png", n)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    star_schema()
    if "--star-only" in sys.argv:              # redraw only the diagram (no CI run needed)
        sys.exit()
    coverage_chart()
    ci_run_image()
