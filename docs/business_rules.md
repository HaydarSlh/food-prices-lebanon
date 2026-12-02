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

Three kinds of index, all equal to 100 in the base month (`config.BASE_MONTH`).

**CPI indices** (simple ratio): `cpi_index = cpi / cpi(base) × 100`, and the same with the food
CPI (`food_cpi_index`). From the IMF series `cpi_all` and `cpi_food`.

**Exchange-rate index** (simple ratio): `fx_index = rate / rate(base) × 100`. The national rate of a
month is the median of the 27 RTP markets; RTP gives them all the same rate (largest spread
between markets in any month: 0.00%).

**Chained food index** (plan, section 5.4), for a scope (one governorate, or all markets for
"National"), all food commodities together. There is no single-commodity index (decision D13):

1. For month t, take every (market, commodity) in the scope priced in t and in the last month
   that has an index.
2. Change of each pair = price(t) / price(that month), using `price_per_unit_lbp`.
3. Per commodity: geometric mean of its pairs' changes.
4. Month change: geometric mean over the commodities.
5. Index(base month) = 100; index(t) = index(last month with an index) × month change.
6. No matched pair: index NULL; the next month is compared with the last month that has an index.
   A scope with no price in the base month cannot start: all its months are NULL.

The geometric mean is `exp(mean(log(change)))`: a doubling and a halving cancel out exactly.
Only changes of the same commodity in the same market enter, never price levels, so a commodity
appearing or disappearing causes no jump. The national index runs its own chain over all
markets; it is never an average of the governorate indices. `n_pairs` and `n_commodities` are
stored per month (NULL in the base month, which has no change).

Worked example (one pair): prices 10 → 10.49 → 11.54 → 11.31 give 100 → 104.9 → 115.4 → 113.1.

**Results, run of 2026-12-01, August 2026 (January 2019 = 100):**

| Index | Value | Multiple since January 2019 |
| --- | --- | --- |
| Chained food index, National, all food | 6,323.2 | × 63.2 |
| CPI, all items | 8,221.8 | × 82.2 |
| CPI, food | 32,776.1 | × 327.8 |
| Exchange rate (market) | 5,907.9 | × 59.1 |

Food index by governorate, August 2026: from 5,142 (Akkar) to 7,300 (Beirut).

`mart_food_index` holds the "All food" index only (decision D13): 9 scopes (8 governorates +
National) × 92 months (January 2019 to August 2026), no NULL month. 19 of the 29 food
commodities have no January 2019 price (bread, rice, sugar, flour among them), so a
single-commodity index could not start at 100 for them; the dashboard's commodity filter shows
prices per standard unit instead (chart 3).

## BR5: one dollar price per commodity and month (chart 3)

For each commodity and month, over the markets that priced it:

`median_usd_market = median(usd_market)`

`median_usd_official_per_unit = median(usd_official_per_unit)`

`n_markets = number of markets with a price`

Stored in `mart_commodity_price` (`commodity`, `month`): 29 food commodities, every month from
2012, 2,279 rows (run of 2026-12-01). Chart 3 plots the two medians and shows `n_markets` on hover.

**Why the median, not the mean:** a wrong price in a minority of markets does not move it.
A market with no value (NULL) is left out of the median.

**What it cannot do:** correct a month in which most markets jump together. Tomato paste in
April 2021: 21 of 22 markets at about 10 times March and May, so the median jumps too
(US$ 1.15 → 13.57 → 1.35 per kg, March to May). Such rows are flagged `is_outlier` in
`fact_price` and kept (plan, section 4).

**The number of markets changes:** up to 27 markets until May 2023, then WFP publishes 8
governorate series. Eggs, April to July 2023: US$ 0.114, 0.099, 0.112, 0.120 each (market rate),
with n_markets 26, 27, 8, 8: the median moves smoothly across the switch. Chart 3 marks June 2023
with a dashed line.
