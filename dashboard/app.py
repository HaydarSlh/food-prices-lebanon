"""The dashboard (plan section 9): the Answer tab and the Pipeline tab with the Run button.

Start it from the repository root, then open http://127.0.0.1:8050 in a browser:

    python -m dashboard.app

It reads only the warehouse (data/warehouse/food_prices.duckdb), through dashboard/data.py.
The callbacks only choose rows and columns; every number is computed by the pipeline.
Files: data.py (the queries), figures.py (the charts and tables), run_button.py (the Run button).
"""
from pathlib import Path

import pandas as pd
from dash import Dash, Input, Output, State, ctx, dcc, html, no_update

from src import config
from src.runtime import default_run_date
from . import data, figures, run_button

DEFAULT_COMMODITY = "Bread (pita)"        # first choice of the commodity filter (chart 3)
NO_DATA = "No warehouse yet: run the pipeline first (Pipeline tab, Run button)."

app = Dash(__name__, title="Food prices in Lebanon", assets_folder=str(Path(__file__).parent / "assets"))


# ---------------------------------------------------------------- layout
def card(title: str, subtitle: str, graph_id: str, table_id: str) -> html.Div:
    """A white card: title, subtitle, the chart, and its table view under it."""
    return html.Div([
        html.H3(title, id=f"{graph_id}-title"),
        html.P(subtitle, className="subtitle"),
        dcc.Graph(id=graph_id, config={"displaylogo": False}),
        html.Div(id=table_id),
    ], className="card")


def answer_tab() -> html.Div:
    return html.Div([
        html.P(id="data-as-of", className="as-of"),
        html.Div([                                 # one row of filters above everything they scope
            html.Label(["Governorate (tiles, charts 1 and 2)",
                        dcc.Dropdown(id="scope", value=config.NATIONAL_SCOPE, clearable=False)]),
            html.Label(["Commodity (chart 3)",
                        dcc.Dropdown(id="commodity", value=DEFAULT_COMMODITY, clearable=False)]),
        ], className="filters"),
        html.Div(id="kpi-tiles", className="tiles"),
        card("Food prices, consumer prices and the dollar since January 2019",
             "Three indices, January 2019 = 100, one axis from 0. Food: chained food price index (WFP). "
             "CPI: all items (IMF). Dollar: market exchange rate (World Bank RTP).",
             "chart-index", "table-index"),
        card("Food price change since January 2019, by governorate",
             "Food price index in the latest month, % change since January 2019. "
             "The selected governorate is in blue.",
             "chart-governorates", "table-governorates"),
        card("Price of one commodity in US dollars",
             "Median over markets, US$ per standard unit, converted at the market rate and at the official "
             "rate. A price, not an index. Not filtered by governorate.",
             "chart-commodity", "table-commodity"),
    ])


def pipeline_tab() -> html.Div:
    running = run_button.is_running()
    return html.Div([
        html.Div([
            html.H3("Run the pipeline"),
            html.P("Local use only. Starts run_pipeline.py on this computer and shows its log live.",
                   className="subtitle"),
            html.Div([
                dcc.DatePickerSingle(id="run-date", date=default_run_date(), display_format="YYYY-MM-DD"),
                dcc.Checklist(id="run-options", value=["skip"], options=[
                    {"label": " use saved raw files (no network: --skip-extract)", "value": "skip"}]),
                html.Button("Run", id="run-button", disabled=running),
            ], className="run-controls"),
            html.P("A run is going on…" if running else "", id="run-status", className="run-status"),
            html.Pre(id="run-log", className="run-log"),
            dcc.Interval(id="tick", interval=1000, disabled=not running),   # reads the log every second
        ], className="card"),
        html.Div([
            html.H3("Architecture"),
            html.Img(src=app.get_asset_url("architecture.svg"), className="architecture",
                     alt="Four sources, extract, stage and test, joins and rules, publish, "
                         "DuckDB warehouse, dashboard"),
        ], className="card"),
        html.Div([html.H3("Last runs"), html.Div(id="runs-table")], className="card"),
        card("Row accounting of the latest run",
             "Every raw WFP row is loaded, quarantined, out of scope (non-food) or an exact copy.",
             "chart-accounting", "table-accounting"),
        html.Div([html.H3("Data tests of the latest run"), html.Div(id="tests-table")], className="card"),
        html.Div([html.H3(id="quarantine-title"), html.Div(id="quarantine-table")], className="card"),
    ])


def make_layout() -> html.Div:
    """Built again at every page load, so the date picker and the Run button start up to date."""
    return html.Div([
        html.H1("Food prices in Lebanon since January 2019"),
        html.P("How has a monthly food price index moved in each governorate, compared with consumer "
               "prices and the market exchange rate?", className="question"),
        dcc.Store(id="refresh", data=0),           # +1 after every finished run: all views reload
        dcc.Tabs([
            dcc.Tab(answer_tab(), label="Answer"),
            dcc.Tab(pipeline_tab(), label="Pipeline"),
        ]),
    ], className="page")


app.layout = make_layout


# ---------------------------------------------------------------- Answer tab callbacks
@app.callback(Output("scope", "options"), Output("commodity", "options"), Input("refresh", "data"))
def fill_filters(_refresh):
    """The choices of the two filters, read from the warehouse."""
    if not data.warehouse_ready():
        return [], []
    return data.scopes(), data.commodities()["commodity_name"].tolist()


@app.callback(
    Output("data-as-of", "children"), Output("kpi-tiles", "children"),
    Output("chart-index", "figure"), Output("table-index", "children"),
    Output("chart-governorates", "figure"), Output("table-governorates", "children"),
    Input("scope", "value"), Input("refresh", "data"))
def update_answer(scope, _refresh):
    """The governorate filter drives the "data as of" line, the two tiles, chart 1 and chart 2."""
    if not data.warehouse_ready():
        empty = figures.empty_figure("No data yet")
        return NO_DATA, [], empty, None, empty, None

    as_of = data.data_as_of()
    last_run = as_of["last_run"].strftime("%d %B %Y") if pd.notna(as_of["last_run"]) else "none yet"
    as_of_text = (f"Data as of the last successful run, {last_run}. "
                  f"Latest price month: {as_of['latest_month']:%B %Y}.")

    lines = data.index_lines(scope)
    changes = data.governorate_change()
    return (
        as_of_text,
        kpi_tiles(scope),
        figures.index_chart(lines, scope),
        figures.table_view(lines, {"month": "Month", "food_index": "Food price index",
                                   "cpi_index": "CPI index", "fx_index": "Exchange-rate index"},
                           {"month": "{:%Y-%m}", "food_index": "{:,.1f}", "cpi_index": "{:,.1f}",
                            "fx_index": "{:,.1f}"}),
        figures.governorate_chart(changes, scope),
        figures.table_view(changes.iloc[::-1], {"scope": "Governorate", "month": "Month",
                                                "pct_change": "% change since January 2019"},
                           {"month": "{:%Y-%m}", "pct_change": "{:+,.0f}%"}),
    )


def signed_pct(value: float) -> str:
    """A change in % with its sign and one decimal: "+1.2%", "-3.5%". A change that rounds to
    zero is written "0.0%" (not "-0.0%", which is what Python prints for -0.02)."""
    rounded = round(value, 1)
    return "0.0%" if rounded == 0 else f"{rounded:+.1f}%"


def kpi_tiles(scope: str) -> list:
    """Tile 1: the food index as "×N since January 2019", with the dollar and CPI under it.
    Tile 2: the change in the latest month, with the month before for comparison."""
    rows = data.kpi_rows(scope)
    if len(rows) < 2:
        return [html.P("Not enough months for the tiles.")]
    latest, before = rows.iloc[0], rows.iloc[1]
    return [
        figures.kpi_tile(
            f"Food prices, {scope}, {latest['month']:%B %Y}",
            f"×{latest['food_multiple']:,.1f}", "since January 2019",
            [f"Dollar (market rate): ×{latest['fx_multiple']:,.1f}",
             f"Consumer prices (CPI): ×{latest['cpi_multiple']:,.1f}"]),
        figures.kpi_tile(
            f"Food prices, {scope}, change in one month",
            signed_pct(latest["change_pct"]), f"{latest['month']:%B} vs {latest['previous_month']:%B %Y}",
            [f"Month before: {signed_pct(before['change_pct'])} "
             f"({before['month']:%B} vs {before['previous_month']:%B %Y})"]),
    ]


@app.callback(
    Output("chart-commodity-title", "children"), Output("chart-commodity", "figure"),
    Output("table-commodity", "children"),
    Input("commodity", "value"), Input("refresh", "data"))
def update_commodity(commodity, _refresh):
    """The commodity filter drives chart 3 only."""
    if not data.warehouse_ready():
        return "Price of one commodity in US dollars", figures.empty_figure("No data yet"), None

    units = data.commodities().set_index("commodity_name")["std_unit"]
    unit = units.get(commodity, "unit")
    title = f"{commodity}: price in US dollars per {unit}"
    prices = data.commodity_prices(commodity)
    if prices.empty:
        last = data.last_price_month(commodity)
        since = f" WFP's last price for it is from {last:%B %Y}." if pd.notna(last) else ""
        return title, figures.empty_figure(f"No price for {commodity} since January 2019.{since}"), None

    x_range = [data.START_MONTH, data.data_as_of()["latest_month"]]   # same months as chart 1
    return (
        title,
        figures.commodity_chart(prices, commodity, unit, x_range),
        figures.table_view(prices, {"month": "Month", "median_usd_market": f"US$ per {unit}, market rate",
                                    "median_usd_official_per_unit": f"US$ per {unit}, official rate",
                                    "n_markets": "Markets"},
                           {"month": "{:%Y-%m}", "median_usd_market": "{:,.2f}",
                            "median_usd_official_per_unit": "{:,.2f}"}),
    )


# ---------------------------------------------------------------- Pipeline tab callbacks
@app.callback(
    Output("runs-table", "children"), Output("chart-accounting", "figure"),
    Output("table-accounting", "children"), Output("tests-table", "children"),
    Output("quarantine-title", "children"), Output("quarantine-table", "children"),
    Input("refresh", "data"))
def update_pipeline(_refresh):
    """run_log, the row accounting and the tests of the latest run, and its quarantined rows."""
    runs = data.last_runs()
    if runs.empty:
        return NO_DATA, figures.empty_figure("No run yet"), None, None, "Quarantine", None

    runs_table = figures.table(runs, {
        "run_date": "Run date", "started_at": "Started", "finished_at": "Finished", "status": "Status",
        "rows_loaded": "Loaded", "rows_quarantined": "Quarantined", "rows_out_of_scope": "Out of scope",
        "rows_duplicate": "Copies", "error": "Error"}, {
        "run_date": "{:%Y-%m-%d}", "started_at": "{:%Y-%m-%d %H:%M:%S}", "finished_at": "{:%Y-%m-%d %H:%M:%S}",
        "rows_loaded": "{:,.0f}", "rows_quarantined": "{:,.0f}", "rows_out_of_scope": "{:,.0f}",
        "rows_duplicate": "{:,.0f}"})

    latest = runs.iloc[0]                          # newest first
    if latest["status"] == "success":
        counts = {"Loaded into fact_price": int(latest["rows_loaded"]),
                  "Quarantined (T2)": int(latest["rows_quarantined"]),
                  "Out of scope (non-food)": int(latest["rows_out_of_scope"]),
                  "Exact copies dropped": int(latest["rows_duplicate"])}
        accounting = figures.accounting_chart(counts)
        accounting_table = figures.table_view(
            pd.DataFrame({"outcome": list(counts), "rows": list(counts.values())}),
            {"outcome": "Outcome", "rows": "Rows"}, {"rows": "{:,}"})
    else:
        accounting = figures.empty_figure("The latest run failed: it has no row accounting.")
        accounting_table = None

    tests = data.test_results(latest["run_date"])
    tests_table = (figures.table(tests, {"test": "Test", "severity": "Severity",
                                         "rows_failed": "Rows failed", "status": "Status"},
                                 {"rows_failed": "{:,.0f}"})
                   if not tests.empty else "No test results for this run date.")

    n_quarantined, quarantined = data.quarantine(latest["run_date"])
    quarantine_title = f"Quarantine of the latest run: {n_quarantined:,} rows"
    quarantine_table = (figures.table(quarantined, {
        "market_name": "Market", "commodity": "Commodity", "month": "Month", "price_lbp": "Price (LBP)",
        "unit_raw": "Unit", "test_name": "Test", "reason": "Reason"},
        {"month": "{:%Y-%m}", "price_lbp": "{:,.0f}"})
        if n_quarantined else "No row was quarantined: every price passed T2.")
    return runs_table, accounting, accounting_table, tests_table, quarantine_title, quarantine_table


@app.callback(
    Output("run-status", "children"), Output("run-status", "className"),
    Output("run-button", "disabled"), Output("tick", "disabled"),
    Output("run-log", "children"), Output("refresh", "data"),
    Input("run-button", "n_clicks"), Input("tick", "n_intervals"),
    State("run-date", "date"), State("run-options", "value"), State("refresh", "data"),
    prevent_initial_call=True)
def run_or_watch(_clicks, _ticks, run_date, options, refresh):
    """A click starts a run; then, every second, show the log until the run ends."""
    if ctx.triggered_id == "run-button":
        problem = run_button.start(run_date, skip_extract="skip" in (options or []))
        if problem:
            return f"✕ {problem}", "run-status failed", False, True, no_update, no_update
        return (f"Running the pipeline for run date {run_date}…", "run-status", True, False,
                "", no_update)

    # a tick of the interval: the run is going on, or has just ended
    run_date = run_button.current["run_date"]
    if run_button.is_running():
        return no_update, no_update, True, False, run_button.log_tail(run_date), no_update
    exit_code = run_button.finish()
    if exit_code is None:          # nothing to watch: the end was already shown in another browser tab
        return no_update, no_update, False, True, no_update, no_update
    log_text = run_button.log_tail(run_date)              # read after the end: the last lines are there
    if exit_code == 0:
        return (f"✓ Run {run_date}: success. Both tabs now show the new data.", "run-status success",
                False, True, log_text, refresh + 1)
    return (f"✕ Run {run_date} failed (exit code {exit_code}). The log below says why.",
            "run-status failed", False, True, log_text, refresh + 1)


if __name__ == "__main__":
    app.run(debug=False)          # http://127.0.0.1:8050, this computer only
