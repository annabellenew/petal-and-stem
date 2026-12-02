# Data Source Index

All files below were generated on 2026-11-30 by
scripts/generate_data.py with random seed 42 in a single run.
The weekly files cover dates after the generation date because
they simulate future weeks for workflow runs.

Synthetic assumptions are documented in
notes/synthetic-assumptions.md.

## Source 1: Synthetic Sales History

- File: data/raw/sales_history.csv
- Source: Internally generated synthetic data
- Generator: scripts/generate_data.py
- Random seed: 42
- Coverage: Daily sales from 2026-06-01 through 2026-11-30
- Records: 920 (915 flower-days plus 5 injected duplicates)
- Injected problems: 21 (see Injected Problems below)
- Purpose: Analyze historical sales and forecast demand

## Source 2: Synthetic Weekly Sales Files

- Generator: scripts/generate_data.py (same run, seed 42)
- Purpose: New input for each /refresh-orders workflow run

| File | Sale dates | Records | Injected problems |
|---|---|---|---|
| data/raw/sales_week_01.csv | 2026-12-01 to 2026-12-07 | 35 | 0 (clean baseline) |
| data/raw/sales_week_02.csv | 2026-12-08 to 2026-12-14 | 35 | 5 |
| data/raw/sales_week_03.csv | 2026-12-08 to 2026-12-21 | 38 | 4 |

sales_week_02.csv has 34 of its 35 flower-days plus one exact
duplicate. The missing flower-day (2026-12-08 Tulip) arrives late
in sales_week_03.csv. sales_week_03.csv also contains a resent
copy of a week 02 record (2026-12-08 Rose), so its earliest sale
date is 2026-12-08.

## Source 3: Synthetic Inventory Snapshots

- Generator: scripts/generate_data.py (same run, seed 42)
- Coverage: End-of-day snapshots of on-hand batches, not history
- Purpose: Track available flower bunches, expiration dates,
  and potential waste. Reference data for workflow runs.
- Injected problems: none

| File | snapshot_date | Batches |
|---|---|---|
| data/raw/inventory.csv | 2026-11-30 | 5 |
| data/raw/inventory_week_01.csv | 2026-12-07 | 8 |
| data/raw/inventory_week_02.csv | 2026-12-14 | 5 |
| data/raw/inventory_week_03.csv | 2026-12-21 | 5 |

## Source 4: Synthetic Supplier Data

- File: data/raw/suppliers.csv
- Generator: scripts/generate_data.py (same run, seed 42)
- Records: 5 (one per flower type)
- Fields include shelf_life_days
- Terms are constant across all workflow runs
- Purpose: Determine supplier pack sizes, purchasing costs,
  delivery lead times, and shelf life. Reference data for
  workflow runs.
- Injected problems: none

## Injected Problems

Answer key: work/data-generation/injected_issues.csv
(30 rows, one per injected problem). For evaluation tests only.
Cleaning and validation scripts must not read it.

| Problem type | History | Week 01 | Week 02 | Week 03 | Total |
|---|---|---|---|---|---|
| Missing value | 6 (4 bunches_sold, 2 stockout) | 0 | 1 (bunches_sold) | 1 (stockout) | 8 |
| Negative quantity | 3 | 0 | 1 | 0 | 4 |
| Unusual quantity | 3 | 0 | 1 | 0 | 4 |
| Late-arriving record | 4 | 0 | 1 | 1 | 6 |
| Exact duplicate | 3 | 0 | 1 | 0 | 4 |
| Conflicting duplicate | 2 | 0 | 0 | 1 | 3 |
| Cross-file duplicate | 0 | 0 | 0 | 1 | 1 |
| Total | 21 | 0 | 5 | 4 | 30 |

## Data Ownership and Privacy

All business data is synthetic and generated for educational
purposes. No external datasets, customer information, or
confidential business records are used.

## Data Reproducibility

The generator uses only the Python standard library and a
single random number generator seeded with 42. It refuses to
run if any output file already exists, so it never overwrites
raw data. To test reproducibility, run it into an empty folder:

    python scripts/generate_data.py --out-dir <empty-dir> --log-dir <empty-dir>

On 2026-11-30, three separate runs (Python 3.15.2) produced
byte-identical files. SHA-256 checksums of the files in
data/raw/:

| File | SHA-256 |
|---|---|
| sales_history.csv | ce37a9302a8b7aed2e109c138d83b51975cc582b8ba6f6bf9a105fb21a4f3b7f |
| sales_week_01.csv | 80b4424791cbae48285676229921d88b60c4fcfe70bb945b30ef7f2ae369531b |
| sales_week_02.csv | 34dde5e1499474781c13cc7e78c431f9255da92a9f4c9673e2dc36232a4fef01 |
| sales_week_03.csv | cffe9fed5dfbc91e4266860a0aba1f831e068b4dc4cc0a4f528529dc668adf1e |
| inventory.csv | 44e62dcdfda2c1bf0f9256bf9cb306ef33d028dc6d4a472f91d87bb320bfd959 |
| inventory_week_01.csv | 2c0da59fe334b8407a3636a0c58afda0222c01300c94639a4ea7c4d0d84f7c96 |
| inventory_week_02.csv | 9edc46ccd0e9df3b4d7ffa5e1f386f7d40e24f39c64089c6949406c83caa74d4 |
| inventory_week_03.csv | f96e5197fec4c6e4c6be2576f2f89b94699a1294f29da889695b31784c3e8129 |
| suppliers.csv | f82d3a8370542cef5c0c8bb6774b5a9c9dec9e364204ba32253ec003b6bb2ae9 |
| injected_issues.csv (work/data-generation/) | 70bfb75155f137b0715cc4fe4a929ab492a4ead0c571f56a8b15690ebfe05987 |

Original raw files will remain unchanged. Cleaning and
validation will occur separately.
