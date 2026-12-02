# Baseline: Initial Sales History (before the /refresh-orders workflow)

This folder preserves the first verified results, produced step by step
before scripts/refresh_orders.py existed, so later workflow runs can be
compared with them.

| Item | Value |
|---|---|
| Status | Verified baseline (not a /refresh-orders run) |
| Input | data/raw/sales_history.csv |
| Inventory snapshot | data/raw/inventory.csv (2026-11-30) |
| Sales data through | 2026-11-30 |
| Planning period | 2026-12-01 to 2026-12-07 |
| Recommended order | 210 bunches |
| Estimated cost | $1,036.00 |
| Forecast weekly demand | 336.33 bunches |
| Expected waste (existing / new order / total) | 0.00 / 5.83 / 5.83 |
| Database run | run-2026-11-30 |

Verification at the time: validate_clean_data 16/16, verify_forecast
0 mismatches, verify_orders 87/87, verify_database 22/22,
verify_dashboard 17/17. See work/context-log.md Entries 5-9.

The hand-verification records in work/forecasting/ and work/purchasing/
refer to these baseline results (results/output/).
