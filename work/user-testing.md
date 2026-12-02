# Outside User Review

AGENTS.md requires collecting feedback on the dashboard from someone
outside the project. This file records that review, the owner's
decisions and the resulting changes (Decision 64).

## Review

| Item | Detail |
|---|---|
| Conducted by | Project owner |
| Reviewer | One person from outside the project (name not recorded) |
| Date recorded | 2026-12-01 |
| Version reviewed | Dashboard after Decision 63 (What to order list, holiday warning, Deploy hidden), showing run-2026-12-21 (planning period Tue 22 Dec to Mon 28 Dec 2026) |
| Method | Reported to Claude Code by the owner. The setting and session length were not recorded |

## Feedback (as reported by the owner)

1. The holiday demand window warning was helpful and clarified
   potential demand concerns.
2. The reviewer was confused about why expected expiration waste was
   so low.
3. The reviewer questioned whether the full "About these numbers"
   section was necessary.

## Owner Decisions

| Feedback | Decision |
|---|---|
| 1. Holiday warning helpful | Keep the holiday demand warning unchanged |
| 2. Low waste confusing | Add a concise explanation of why projected waste is low for the current inventory snapshot |
| 3. "About these numbers" too long | Make the detailed section collapsible to reduce clutter, but keep the essential data limitations visible |

Constraints: no change to the underlying calculations or raw data.

## Resulting Improvements

### 1. Holiday warning: kept

No change. checks/verify_dashboard.py now also checks that the warning
is still shown for this planning period.

### 2. "Why expected waste is 0.59 bunches"

A short explanation now appears under "Expiration risk", above the
waste table. Every number is read from the verified results in
SQLite; nothing is recalculated. For the current snapshot it reads:

> **Why expected waste is 0.59 bunches**
> - **Current stock:** all 108 bunches in stock are forecast to sell
>   before they expire. That is only 29% of this week's forecast
>   demand (375.66 bunches), and the oldest stock is sold first.
> - **New order:** orders cover forecast demand only, rounded up to
>   whole supplier packs, with no safety stock. Rounding adds 23.34
>   extra bunches; 0.59 may expire unsold and the rest are still usable
>   after Mon 28 Dec 2026.
> - **Caution:** waste will be higher if sales fall short of the
>   forecast.

The numbers check out by hand against order_recommendations
(run-2026-12-21):

- Usable stock: 19 + 28 + 11 + 33 + 17 = 108.
- Share of demand: 108 / 375.66 = 28.7%, shown as 29%.
- Pack rounding excess: 4.50 + 0.59 + 1.59 + 10.08 + 6.58 = 23.34.
- New-order waste: 0.59 (tulips, last usable on 28 Dec).
- Existing-stock waste: 0.00.

The text adapts to what is selected and to future runs:

- If current stock is expected to expire, it says how much.
- If no new-order waste is expected, it says all rounding extras stay
  usable.
- With the flower filter, the figures cover only the selected flowers.

The caution line was added so the explanation does not suggest that
waste is guaranteed to stay low. The low figure depends on sales
matching the forecast.

### 3. "About these numbers": collapsible, with key limits visible

- **Visible:** one line reads "Key limits: synthetic data from a
  simulated shop · forecasts are estimates that may underestimate
  holiday demand and do not guarantee future sales · no safety stock ·
  recommendations only; no orders are placed."
- **Collapsed:** the full list sits under "How the forecast works and
  other details". It covers the forecast method, sell-out days,
  holiday distortion, the one-week horizon and the holiday warning.
- **Also still visible:** the synthetic-data banner at the top of the
  page.

## Results

| Measure | Before | After |
|---|---|---|
| Waste explained on the page | No | Yes, 3 bullet points with figures from the database |
| "About these numbers" height on a 390 px phone | 887 px (more than one screen) | 488 px collapsed (key limits and footer visible) |
| Essential limitations visible without clicking | Yes (full list) | Yes (one-line summary plus the top banner) |
| checks/verify_dashboard.py | 28 checks | 31 of 31 pass |
| New checks on the previous app.py | n/a | 29 of 31: both new feature checks fail, as expected |
| Browser console (Chrome DevTools MCP) | 0 messages | 0 messages |
| Calculations | n/a | Unchanged: validate_clean_data 28/28; verify_forecast 0 mismatches; verify_orders 92/92 ($1,467.25); verify_database 22/22 |

The three new checks are:

- the waste explanation is shown, with stock, pack-rounding and
  caution figures taken from the database;
- the details are in a collapsible section, the "Key limits" line is
  outside it, and the key limitation phrases are visible;
- the holiday warning is still shown.

Raw files, cleaned data, outputs, the database and all files in
work/runs/ were unchanged (SHA-256). The earlier screenshots in
work/mcp-testing/ are unchanged.

## Screenshots

| Before (work/user-testing/before/) | After (work/user-testing/after/) |
|---|---|
| desktop-expiration-risk.webp | desktop-expiration-risk.webp |
| desktop-about-these-numbers.webp | desktop-about-collapsed.webp, desktop-about-expanded.webp |
| mobile-390-expiration-risk.webp | mobile-390-expiration-risk.webp |
| mobile-390-about-these-numbers.webp | mobile-390-about-collapsed.webp |

Check outputs: work/user-testing/verify_dashboard_after.txt and
work/user-testing/verify_dashboard_new_checks_on_previous_app.txt.

## Limitations

- This was one reviewer. The feedback was relayed by the owner, so no
  direct observation or timing was recorded.
- The changes have not yet been shown to the reviewer again to
  confirm they resolve the confusion.
- The waste explanation adds about 300 px to the Expiration risk
  section on a phone. The total page height stayed about the same
  (4,492 to 4,500 px), because the About section became shorter.
