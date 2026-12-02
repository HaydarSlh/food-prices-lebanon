# Business rules

The project's own definitions, applied in `src/transform/rules.py` after the joins
(`src/transform/joins.py`). Parameters such as the base month are arguments, set in
`src/config.py`; no rule reads the clock.

Worked example used below: **bread (pita), Beirut, August 2026**, from the run of 2026-12-01.

| Input | Value | From |
| --- | --- | --- |
| `price_lbp` | 86,119.85 LBP for an 800 G pack | WFP |
| `qty_in_std_unit`, `std_unit` | 0.8, kg | `config/units.csv` (`800 G`) |
| `fx_lbp_per_usd` | 89,504.61 LBP per US$ | RTP, Beirut, August 2026 (join J1) |
| `cpi` | 8,816.35 (December 2013 = 100) | IMF, August 2026 (join J2) |
| CPI of the base month | 107.2318 | IMF, January 2019 |

## Joins before the rules

| Join | Key | Adds | If no match |
| --- | --- | --- | --- |
| J1 | (`market_name`, `month`) | `fx_lbp_per_usd` | row kept, value NULL, reported in the log |
| J2 | `month` | `cpi` (all-items CPI) | row kept, value NULL, reported in the log |

Both are left joins checked with `validate="many_to_one"`; the row count is asserted unchanged.
Run of 2026-12-01: 34,134 rows in, 34,134 out, 0 unmatched in either join.

## BR1: price per standard unit

`price_per_unit_lbp = price_lbp / qty_in_std_unit`

WFP prices packs of different sizes (800 G of bread, 5 L of oil, 30 eggs). Dividing by the
pack size in kg, L or items makes prices comparable.
Example: 86,119.85 / 0.8 = **107,649.81 LBP per kg**.
NULL only if the unit is unknown, and such rows are quarantined by data test T2 before this rule.

## BR2: dollar prices per unit, at the market rate and at the official rate

`usd_market = price_per_unit_lbp / fx_lbp_per_usd`

`usd_official_per_unit = usd_official / qty_in_std_unit`

WFP's own dollar price (`usd_official`) uses the official rate, which stayed near 1,507.5 LBP
until 2022 while the market rate rose. In May 2022 WFP's dollar prices were 19.2 times the
market-rate price (median over all food rows). The market rate is what people paid.

`usd_official` is per pack, as WFP delivered it, and is kept unchanged for traceability.
`usd_official_per_unit` puts it on the same unit as `usd_market`; chart 3 compares these two.

Example: market rate 107,649.81 / 89,504.61 = **US$ 1.20 per kg**;
official rate US$ 0.96 per 800 G pack / 0.8 = **US$ 1.20 per kg** (since 2024 both rates are
about 89,500, so the two agree; before 2023 they are far apart).
`usd_market` is NULL when J1 found no rate for that market and month.

## BR3: real price (prices of the base month)

`real_price_lbp = price_per_unit_lbp × CPI(base_month) / CPI(month)`, base month January 2019.

Takes general inflation out: the result is what the price would be in January 2019 LBP.
Deflated by the all-items CPI (`config.DEFLATOR_SERIES = "cpi_all"`). In the base month,
real price = nominal price.
Example: 107,649.81 × 107.2318 / 8,816.35 = **1,309.33 LBP of January 2019 per kg**.
NULL when J2 found no CPI for that month. If the base month itself has no CPI, the rule stops
the run.

## BR4: indices (January 2019 = 100)

To be written with the chained food index (plan, sections 5.3 and 5.4).
