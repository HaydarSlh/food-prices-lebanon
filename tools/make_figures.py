"""Make the two generated figures of the report and slides (docs/report/figures/).

Run from the project root, after a pipeline run (it reads the warehouse) and with the GitHub CLI
logged in (it reads one CI run):
    pip install -r tools/requirements.txt
    python tools/make_figures.py [CI run id]

- coverage.png: how many food commodities WFP priced each month (decision record 3.4: why the
  food index is chained);
- ci_run.png: the steps of one green CI run, drawn like a terminal (like the proposal's proof).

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

DB = "data/warehouse/food_prices.duckdb"
OUT = Path("docs/report/figures")
CI_RUN = sys.argv[1] if len(sys.argv) > 1 else "46980690262"   # main, after PR #5 was merged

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


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    coverage_chart()
    ci_run_image()
