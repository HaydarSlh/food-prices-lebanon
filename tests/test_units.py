"""The four unit tests of the plan (section 10): U1 to U4. No network, small hand-made inputs.

Run from the repository root:  pytest -v
"""
import math

import pandas as pd
import pytest

from src.extract.wfp_prices import parse_csv
from src.load import warehouse
from src.quality import checks
from src.quality.runner import QualityRunner
from src.transform import rules, staging

HEADER = "date,admin1,admin2,market,market_id,price\n"
ROWS = ("2012-08-15,Akkar,Akkar,Akkar,1684,1000\n"     # line 2 is a real price (profiling)
        "2012-08-15,Beirut,Beirut,Beirut,1686,1200\n"
        "2012-09-15,Akkar,Akkar,Akkar,1684,1100\n")
TAG_ROW = "#date,#adm1+name,#adm2+name,#loc+market+name,#loc+market+code,#value\n"


def test_u1_parse_csv_keeps_every_real_row():
    """U1: parse_csv keeps every real row, with and without a '#' tag row."""
    without_tags = parse_csv((HEADER + ROWS).encode("utf-8"))
    with_tags = parse_csv((HEADER + TAG_ROW + ROWS).encode("utf-8"))

    assert len(without_tags) == 3                       # line 2 is kept: it is a real price
    assert len(with_tags) == 3                          # only the tag row is dropped
    assert not with_tags["date"].str.startswith("#").any()
    assert without_tags["date"].iloc[0] == "2012-08-15"


def test_u2_unit_conversion_and_unknown_unit():
    """U2: known units give the right quantity and standard unit (BR1); an unknown unit is flagged."""
    prices = pd.DataFrame({
        "unit_raw": ["900 G", "30 pcs", "Head", "5 L", "2 BOXES"],
        "price_lbp": [900.0, 3000.0, 500.0, 1000.0, 700.0],
        "month": pd.to_datetime(["2020-01-01"] * 5),
    })
    out = rules.br1_price_per_unit(staging.attach_units(prices, staging.load_units()))

    assert out["qty_in_std_unit"].tolist()[:4] == [0.9, 30, 1, 5]
    assert out["std_unit"].tolist()[:4] == ["kg", "each", "each", "L"]
    assert out["price_per_unit_lbp"].tolist()[:4] == pytest.approx([1000, 100, 500, 200])

    # the unknown unit has no quantity, and data test T2 flags it with the reason
    assert math.isnan(out["qty_in_std_unit"].iloc[4])
    failing = checks.t2_usable_price(out, run_date="2026-12-01")
    assert failing["unit_raw"].tolist() == ["2 BOXES"]
    assert failing["reason"].iloc[0] == "unit not in config/units.csv"


def prices_table(rows):
    """(market_id, commodity, month, price) tuples -> the columns chained_index needs."""
    df = pd.DataFrame(rows, columns=["market_id", "commodity", "month", "price_per_unit_lbp"])
    df["month"] = pd.to_datetime(df["month"])
    return df


def test_u3_chained_index():
    """U3: the plan's worked example; a commodity appearing or disappearing causes no jump;
    a gap month is NULL and the chain continues."""
    example = rules.chained_index(prices_table([
        ("m1", "A", "2019-01-01", 10.00), ("m1", "A", "2019-02-01", 10.49),
        ("m1", "A", "2019-03-01", 11.54), ("m1", "A", "2019-04-01", 11.31),
    ]), "2019-01", "2019-04")
    assert example["food_index"].round(1).tolist() == [100.0, 104.9, 115.4, 113.1]

    # B appears in March at 50x A's price, A disappears in April: neither moves the index
    appear = rules.chained_index(prices_table([
        ("m1", "A", "2019-01-01", 10), ("m1", "A", "2019-02-01", 11), ("m1", "A", "2019-03-01", 11),
        ("m1", "B", "2019-03-01", 500), ("m1", "B", "2019-04-01", 500),
    ]), "2019-01", "2019-04")
    assert appear["food_index"].tolist() == pytest.approx([100, 110, 110, 110])

    # no price in March: March is NULL, April is compared with February
    gap = rules.chained_index(prices_table([
        ("m1", "A", "2019-01-01", 10), ("m1", "A", "2019-02-01", 11), ("m1", "A", "2019-04-01", 12.1),
    ]), "2019-01", "2019-04")
    assert gap["food_index"].iloc[[0, 1, 3]].tolist() == pytest.approx([100, 110, 121])
    assert math.isnan(gap["food_index"].iloc[2])


def small_warehouse_tables() -> dict:
    """One market, one commodity, two months: every warehouse table, with its exact columns."""
    d1, d2 = pd.Timestamp("2019-01-01").date(), pd.Timestamp("2019-02-01").date()
    return {
        "dim_date": pd.DataFrame({
            "date_key": [201901, 201902], "month_start": [d1, d2], "year": [2019, 2019],
            "quarter": [1, 1], "month_name": ["January", "February"], "cpi": [107.2, 107.4],
            "cpi_index": [100.0, 100.2], "food_cpi_index": [100.0, 99.9],
            "fx_lbp_per_usd": [1515.0, 1515.0], "fx_index": [100.0, 100.0], "official_rate": [1507.5, 1507.5]}),
        "dim_market": pd.DataFrame({
            "market_key": [1], "market_id": ["1684"], "market_name": ["Akkar"], "district": ["Akkar"],
            "governorate": ["Akkar"], "latitude": [34.53], "longitude": [36.08]}),
        "dim_commodity": pd.DataFrame({
            "commodity_key": [1], "commodity_id": ["92"], "commodity_name": ["Eggs"], "category": ["meat, fish and eggs"],
            "unit_raw": ["30 pcs"], "std_unit": ["each"], "qty_in_std_unit": [30.0]}),
        "fact_price": pd.DataFrame({
            "date_key": [201901, 201902], "market_key": [1, 1], "commodity_key": [1, 1],
            "price_lbp": [5400.0, 5700.0], "price_per_unit_lbp": [180.0, 190.0], "real_price_lbp": [180.0, 189.6],
            "fx_lbp_per_usd": [1515.0, 1515.0], "usd_market": [0.119, 0.125], "usd_official": [3.58, 3.78],
            "usd_official_per_unit": [0.119, 0.126], "is_outlier": [False, False], "run_date": [d2, d2]}),
        "mart_food_index": pd.DataFrame({
            "scope": ["National", "National"], "month": [d1, d2], "food_index": [100.0, 105.6],
            "n_pairs": pd.array([pd.NA, 1], dtype="Int64"), "n_commodities": pd.array([pd.NA, 1], dtype="Int64")}),
        "mart_commodity_price": pd.DataFrame({
            "commodity": ["Eggs", "Eggs"], "month": [d1, d2], "median_usd_market": [0.119, 0.125],
            "median_usd_official_per_unit": [0.119, 0.126], "n_markets": [1, 1]}),
    }


def test_u4_publish_twice_is_identical(tmp_path):
    """U4: publishing the same tables twice into a temporary DuckDB gives identical counts and checksums."""
    db = tmp_path / "test.duckdb"
    tables = small_warehouse_tables()

    warehouse.publish(db, tables, QualityRunner("2019-02-01", "2019-02-02T08:00:00"))
    first = warehouse.table_checksums(db)
    warehouse.publish(db, tables, QualityRunner("2019-02-01", "2019-02-02T08:00:00"))
    second = warehouse.table_checksums(db)

    assert first["rows"].tolist() == [2, 1, 1, 2, 2, 2]   # dim_date ... mart_commodity_price
    assert first.equals(second)                           # same rows, same checksums: replaced, not appended
