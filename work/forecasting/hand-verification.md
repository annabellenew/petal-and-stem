# Hand Verification: Initial Demand Forecast

Purpose: Two forecast calculations for the project owner to check
by hand (AGENTS.md: verify at least two calculations by hand with
the project owner; Decision 22).

Source values can be found in data/raw/sales_history.csv. Line
numbers count the header as line 1, so they match the line numbers
shown by a text editor.

Forecast output: work/runs/2026-11-30_baseline_sales_history/results/output/demand_forecast.csv
(data through 2026-11-30; output/demand_forecast.csv now holds later runs).

Rule recap (Decisions 40-42): average bunches_sold on the same
weekday in the four previous weeks. Do not use stockout days,
Unknown stockout status, outliers excluded from forecasting, or
excluded records. At least 2 valid observations are needed.
Round half up to 2 decimals.

## Calculation 1: Tulip, Tuesday 2026-12-01

Shows a record removed by cleaning and rounding of a repeating
decimal.

| Same weekday | Raw line | Raw value | Stockout | Used? | Why |
|---|---|---|---|---|---|
| Tue 2026-11-24 | 888 | -11 | No | No | Negative quantity, excluded by rule C7 (see data/clean/sales_exceptions.csv) |
| Tue 2026-11-17 | 853 | 5 | No | Yes | |
| Tue 2026-11-10 | 818 | 9 | No | Yes | |
| Tue 2026-11-03 | 783 | 3 | No | Yes | |

- Valid observations: 3 (at least 2, so no fallback)
- Sum: 5 + 9 + 3 = 17
- Average: 17 / 3 = 5.666...
- Rounded to 2 decimals: **5.67 bunches**
- Output file value: 5.67

## Calculation 2: Lily, Sunday 2026-12-06

Shows stockout days being excluded, leaving exactly the minimum
number of observations.

| Same weekday | Raw line | Raw value | Stockout | Used? | Why |
|---|---|---|---|---|---|
| Sun 2026-11-29 | 914 | 2 | Yes | No | Stockout day; sales may understate demand |
| Sun 2026-11-22 | 879 | 3 | No | Yes | |
| Sun 2026-11-15 | 844 | 3 | No | Yes | |
| Sun 2026-11-08 | 809 | 5 | Yes | No | Stockout day; sales may understate demand |

- Valid observations: 2 (exactly the minimum, so no fallback)
- Sum: 3 + 3 = 6
- Average: 6 / 2 = **3.00 bunches**
- Output file value: 3.00

Note: Both excluded days are stockouts, so true Sunday Lily demand
was probably higher than 3. This forecast may be low.

## Owner Sign-Off

| Calculation | Owner result | Matches? | Initials | Date |
|---|---|---|---|---|
| 1. Tulip 2026-12-01 | 5.67 bunches | Yes | AN | 2026-12-01 |
| 2. Lily 2026-12-06 | 3.00 bunches | Yes | AN | 2026-12-01 |

Recorded by Claude Code on 2026-12-01 at the project owner's instruction.
The owner independently recalculated these figures by hand and
reported that the results match the recorded figures.
