"""The charts, tables and tiles of the dashboard: how things look, not what they say.

Design rules followed (the dataviz method used for this project):
- one y-axis per chart; the three lines of chart 1 are all indices (January 2019 = 100);
- thin marks (2 px lines, bars at most ~24 px thick), solid hairline gridlines, no chart junk;
- a legend for two or more series, plus the value at the end of each line;
- the colours are validated for colour-blind readers; a series keeps its colour everywhere;
- every chart has a "Table view" with the same numbers;
- status colours (green, red, amber) always come with an icon and a word.
"""
import math

import pandas as pd
import plotly.graph_objects as go
from dash import html

# ---------------------------------------------------------------- colours and fonts
SURFACE = "#ffffff"      # chart background
INK = "#191919"          # main text
INK_2 = "#666666"        # secondary text: axis ticks and titles, legend
GRID = "#e7e7e7"         # gridlines (hairline)
AXIS = "#c2c2c2"         # axis lines
MUTED = "#c2c2c2"        # the bars that are not selected (chart 2)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"   # categorical slots 1 to 3 (validated)
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'

# status: an icon and a colour, always shown next to the word itself
STATUS = {
    "success": ("✓", "#0aac23"), "pass": ("✓", "#0aac23"),
    "failed": ("✕", "#dc3c3d"), "fail": ("✕", "#dc3c3d"),
    "quarantined": ("!", "#fbb315"),
}

JUNE_2023 = "2023-06-01"   # WFP's change of method (section 4): annotated on chart 3


# ---------------------------------------------------------------- shared look
def style(fig: go.Figure, y_title: str = "", height: int = 380) -> go.Figure:
    """Apply the common look to a figure: white surface, hairline grid, legend on top."""
    fig.update_layout(
        template="none", height=height, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=13, color=INK_2), separators=".,",
        margin=dict(l=64, r=72, t=56, b=48),
        legend=dict(orientation="h", x=0, y=1.02, xanchor="left", yanchor="bottom", font_color=INK),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=AXIS, font=dict(family=FONT, color=INK)),
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, ticks="outside", tickcolor=AXIS)
    fig.update_yaxes(title_text=y_title, gridcolor=GRID, gridwidth=1, zeroline=False, linecolor=AXIS)
    return fig


def empty_figure(message: str, height: int = 300) -> go.Figure:
    """A blank chart with a message in the middle (no data for this choice)."""
    fig = go.Figure()
    fig.add_annotation(text=message, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                       font=dict(size=14, color=INK_2))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, height=height)


def add_end_label(fig: go.Figure, df: pd.DataFrame, column: str, text_format: str) -> None:
    """Write the last value of a line just right of its end (direct label)."""
    points = df.dropna(subset=[column])
    if points.empty:
        return
    last = points.iloc[-1]
    fig.add_annotation(x=last["month"], y=last[column], text=text_format.format(last[column]),
                       xanchor="left", xshift=6, showarrow=False, font=dict(color=INK, size=12))


# ---------------------------------------------------------------- Answer tab charts
def index_chart(df: pd.DataFrame, scope: str) -> go.Figure:
    """Chart 1: food index, CPI index and exchange-rate index; linear axis from 0."""
    fig = go.Figure()
    lines = [("food_index", f"Food price index, {scope}", BLUE),
             ("cpi_index", "Consumer price index (CPI)", ORANGE),
             ("fx_index", "Exchange-rate index (LBP per US$)", AQUA)]
    for column, name, colour in lines:
        fig.add_trace(go.Scatter(x=df["month"], y=df[column], name=name, mode="lines",
                                 line=dict(color=colour, width=2), hovertemplate="%{y:,.0f}"))
        add_end_label(fig, df, column, "{:,.0f}")
    style(fig, "Index, January 2019 = 100")
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(hoverformat="%B %Y")
    fig.update_yaxes(rangemode="tozero", tickformat=",.0f")
    return fig


def governorate_chart(df: pd.DataFrame, selected: str) -> go.Figure:
    """Chart 2: % change since January 2019 per governorate, sorted; the selected one in blue."""
    # df is sorted smallest first; Plotly draws the first bar at the bottom, so the largest is on top
    colours = [BLUE if scope == selected else MUTED for scope in df["scope"]]
    fig = go.Figure(go.Bar(
        x=df["pct_change"], y=df["scope"], orientation="h", marker_color=colours,
        text=[f"{value:+,.0f}%" for value in df["pct_change"]], textposition="outside", cliponaxis=False,
        textfont=dict(color=INK, size=12), hovertemplate="%{y}: %{x:+,.0f}%<extra></extra>"))
    style(fig, height=60 + 36 * len(df))          # 36 px per bar: the bar is ~22 px, the rest is air
    fig.update_layout(bargap=0.4, barcornerradius=4, margin=dict(l=140, r=72, t=16, b=40))
    fig.update_xaxes(rangemode="tozero", ticksuffix="%", tickformat=",.0f", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(gridcolor=SURFACE, tickfont=dict(color=INK))
    return fig


def commodity_chart(df: pd.DataFrame, commodity: str, unit: str, x_range: list) -> go.Figure:
    """Chart 3: median US$ price per standard unit, at the market rate and at the official rate."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["median_usd_market"], name="At the market exchange rate", mode="lines",
        line=dict(color=BLUE, width=2), customdata=df["n_markets"],
        hovertemplate="US$ %{y:,.2f} (median of %{customdata} markets)"))
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["median_usd_official_per_unit"], name="At the official exchange rate",
        mode="lines", line=dict(color=ORANGE, width=2), hovertemplate="US$ %{y:,.2f}"))
    # end labels; when the two last prices are close (as since 2024) one label would hide the other,
    # so the market-rate line gets a single label for both
    last = df.dropna(subset=["median_usd_market", "median_usd_official_per_unit"]).tail(1)
    close = (not last.empty and abs(last["median_usd_market"].iloc[0] - last["median_usd_official_per_unit"].iloc[0])
             < 0.05 * df[["median_usd_market", "median_usd_official_per_unit"]].max().max())
    if close:
        add_end_label(fig, df, "median_usd_market", "US$ {:,.2f} (both rates)")
    else:
        add_end_label(fig, df, "median_usd_market", "US$ {:,.2f}")
        add_end_label(fig, df, "median_usd_official_per_unit", "US$ {:,.2f}")

    # the dashed line marks an event (not a gridline): WFP's change of method in June 2023
    fig.add_shape(type="line", x0=JUNE_2023, x1=JUNE_2023, yref="paper", y0=0, y1=1,
                  line=dict(color=INK_2, width=1, dash="dash"))
    fig.add_annotation(x=JUNE_2023, y=1, yref="paper", xanchor="left", yanchor="top", xshift=4,
                       showarrow=False, text="WFP switches from 27 markets<br>to 8 governorate series",
                       align="left", bgcolor=SURFACE, font=dict(size=12, color=INK_2))
    style(fig, f"US$ per {unit}")
    fig.update_layout(hovermode="x unified", margin=dict(r=140))     # room for the end label
    fig.update_xaxes(range=x_range, hoverformat="%B %Y")
    fig.update_yaxes(rangemode="tozero")
    return fig


def accounting_chart(counts: dict) -> go.Figure:
    """Pipeline tab: where every raw WFP row of the latest run went, one bar per outcome."""
    labels = list(counts)[::-1]                    # reversed: the first outcome is drawn on top
    values = [counts[label] for label in labels]
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h", marker_color=BLUE, text=[f"{value:,}" for value in values],
        textposition="outside", cliponaxis=False,
        textfont=dict(color=INK, size=12), hovertemplate="%{y}: %{x:,} rows<extra></extra>"))
    style(fig, height=60 + 36 * len(labels))
    fig.update_layout(bargap=0.4, barcornerradius=4, margin=dict(l=200, r=72, t=16, b=40))
    fig.update_xaxes(rangemode="tozero", tickformat=",", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(gridcolor=SURFACE, tickfont=dict(color=INK))
    return fig


# ---------------------------------------------------------------- tables, tiles, status
def status_label(status: str) -> html.Span:
    """A status as icon + word, e.g. "✓ pass" with a green tick. Never colour alone."""
    icon, colour = STATUS.get(status, ("•", INK_2))
    return html.Span([html.Span(icon, className="status-icon", style={"color": colour}), f" {status}"])


def format_cell(value, fmt: str | None):
    """One table cell as text: missing values as "–", numbers with the column's format."""
    if value is None or (isinstance(value, float) and math.isnan(value)) or value is pd.NaT:
        return "–"
    return fmt.format(value) if fmt else str(value)


def table(df: pd.DataFrame, columns: dict[str, str], formats: dict[str, str] | None = None) -> html.Table:
    """An HTML table of `df`. `columns` maps column name -> heading; `formats` maps column name
    -> a format string such as "{:,.0f}". A column named "status" is shown with its icon."""
    formats = formats or {}
    header = html.Tr([html.Th(heading) for heading in columns.values()])
    rows = []
    for record in df.to_dict("records"):
        cells = [status_label(record[name]) if name == "status" else format_cell(record[name], formats.get(name))
                 for name in columns]
        rows.append(html.Tr([html.Td(cell) for cell in cells]))
    return html.Table([html.Thead(header), html.Tbody(rows)], className="data-table")


def table_view(df: pd.DataFrame, columns: dict[str, str], formats: dict[str, str] | None = None) -> html.Details:
    """The table twin of a chart, folded under "Table view"."""
    return html.Details([html.Summary("Table view"), table(df, columns, formats)], className="table-view")


def kpi_tile(label: str, value: str, value_note: str, details: list[str]) -> html.Div:
    """A stat tile: a label, one big number, and smaller lines under it."""
    return html.Div([
        html.Div(label, className="tile-label"),
        html.Div([html.Span(value, className="tile-value"), html.Span(value_note, className="tile-note")]),
        *[html.Div(line, className="tile-detail") for line in details],
    ], className="tile")
