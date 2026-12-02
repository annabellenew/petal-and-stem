# Dashboard Test Report: Chrome DevTools MCP

- Date: 2026-12-01
- Tester: Claude Code, using Chrome DevTools MCP (chrome-devtools-mcp
  1.14.0 driving Chrome 158)
- Dashboard: http://localhost:8501 (app.py, Streamlit 1.67.0), running
  locally against data/petal_and_stem.db
- Intended user: a small flower shop owner deciding which flowers to
  buy each week

MCP configuration during the test: local project scope; usage
statistics, CrUX lookups and update checks disabled; isolated
temporary browser profile; navigation allowed only to localhost:8501
and 127.0.0.1:8501.

Scope: testing only. The dashboard code, data and database were not
changed. No other website was opened. Every network request went to
localhost:8501.

## Summary

| # | Check | Result |
|---|---|---|
| 1 | Dashboard loads | **Pass** |
| 2 | Four key metrics match the latest verified results | **Pass** |
| 3 | Purchasing recommendations appear first | **Pass** |
| 4 | Business labels and data dates are clear | **Pass, with minor wording issues** |
| 5 | Flower filter and forecast table work | **Pass** |
| 6 | Charts and tables readable at desktop width (1366 px) | **Pass** |
| 7 | Usable at mobile width (390 px) | **Partial**: readable with no page-level sideways scroll, but the order quantities are hidden off the right edge of the purchase table |
| 8 | Browser console errors | **Pass**: 0 messages (no errors or warnings) |
| 9 | Page loading time | Measured; see below. Acceptable for a local tool |

## Detailed Findings

### 1. The dashboard loads

The page loaded at http://localhost:8501 with the title "Petal & Stem
| Weekly Orders". There were no failed requests: 136 resources, all
from localhost:8501, all HTTP 200. The page made no requests to any
other site.

### 2. Key metrics match the latest verified run

The latest verified run is run-2026-12-21 (work/runs/2026-12-01T171639_sales_week_03).

| Metric | Dashboard | Verified run log | Match |
|---|---|---|---|
| Recommended order | 291 bunches | 291 | Yes |
| Estimated purchasing cost | $1,467.25 | $1,467.25 | Yes |
| Forecast weekly demand | 375.66 bunches | 375.66 | Yes |
| Total expected waste | 0.59 bunches | 0.59 (0 existing + 0.59 new order) | Yes |

The per-flower table matches the run log:

| Flower | In stock | Forecast | Order | Packs | Cost | Delivery |
|---|---|---|---|---|---|---|
| Rose | 19 | 114.50 | 100 | 10 x 10 | $650.00 | Wed 23 Dec |
| Tulip | 28 | 67.41 | 40 | 4 x 10 | $170.00 | Wed 23 Dec |
| Lily | 11 | 44.41 | 35 | 7 x 5 | $271.25 | Thu 24 Dec |
| Carnation | 33 | 82.92 | 60 | 5 x 12 | $180.00 | Tue 22 Dec |
| Daisy | 17 | 66.42 | 56 | 7 x 8 | $196.00 | Tue 22 Dec |

The footer shows "Results from verified workflow run run-2026-12-21".

### 3. Purchasing recommendations appear first

The page order is:

1. Title
2. Synthetic-data notice
3. Data dates
4. Flower filter
5. The four metrics
6. **Recommended purchases**
7. Expiration risk
8. Shortage alerts
9. Projected daily demand
10. About these numbers

At desktop width the purchase table is visible on the first screen.
Evidence: desktop-1-metrics-and-purchases.webp.

### 4. Labels and data dates

Clear:

- The data dates are shown at the top in plain form: "Inventory
  counted: Mon 21 Dec 2026", "Sales data through: Mon 21 Dec 2026",
  and "Planning period: Tue 22 Dec to Mon 28 Dec 2026".
- Column names are business terms with units, such as "In stock now
  (bunches)", "Supplier packs" and "Expected delivery".
- Each metric has a help icon.
- The limitations are stated in "About these numbers": synthetic
  data, how the forecast works, holiday distortion, no guarantee, no
  safety stock, and recommendations only.

Minor issues:

- a. Grammar in the shortage alerts: "The 1 day in between rely on…"
  should read "relies on".
- b. The alerts show "4.5 leftover bunches", while the tables use 2
  decimals ("4.50").
- c. Whole-bunch stock counts are shown as "19.00", "28.00", which
  could suggest part bunches.
- d. The footer timestamp uses machine format ("loaded
  2026-12-01T17:16:45"), unlike the friendly dates elsewhere.
- e. The holiday note mentions Thanksgiving but not that **this
  planning week contains Christmas Eve and Christmas Day**. That is
  the main reason this week's forecast is likely too low.
- f. Streamlit's **"Deploy"** button is visible at the top right. It
  is a developer control. A shop owner could click it and start a
  publish flow, which needs your approval.
- g. During loading, the browser tab briefly shows "Streamlit" before
  "Petal & Stem | Weekly Orders".

### 5. Flower filter and forecast table

Removing flowers one at a time gave these totals:

| Flowers shown | Order | Cost | Demand | Waste | Expected (from run log) |
|---|---|---|---|---|---|
| All five | 291 | $1,467.25 | 375.66 | 0.59 | match |
| Without Rose | 191 | $817.25 | 261.16 | 0.59 | 291−100, 1,467.25−650, 375.66−114.50: match |
| Tulip, Carnation, Daisy | 156 | $546.00 | 216.75 | 0.59 | match |
| Tulip, Daisy | 96 | $366.00 | 133.83 | 0.59 | match |
| Tulip only | 40 | $170.00 | 67.41 | 0.59 | match |
| None | "Select at least one flower to see results." | | | | clear message |

- The caption ("Totals for Tulips."), the purchase and waste tables,
  the alerts, the chart lines and the daily forecast table all
  followed the filter.
- All 35 daily forecast values in the table match
  output/demand_forecast.csv, and each flower's row adds up to its
  weekly forecast.

Minor issues:

- The chart legend still lists all five flowers when only Tulip is
  selected.
- The "Show the daily forecast as a table" section closes again after
  each filter change.

Evidence: desktop-5-filter-tulip-only.webp and
desktop-6-filter-tulip-chart-and-table.webp.

### 6. Desktop readability (1366 x 900)

- The tables are fully visible with no sideways scrolling.
- Numbers are right-aligned, costs are shown as currency, and delivery
  dates are readable.
- The chart has a clear axis title, day labels, a legend and five
  distinct colours.

Evidence: desktop-1 to desktop-4.

Minor issue: a layout-shift score of 0.13 was recorded while the page
filled in. Google's "good" threshold is 0.1. Content visibly moves
once while loading.

### 7. Mobile (390 x 844, touch, 3x pixel density)

Works:

- No sideways scrolling of the page itself.
- Text is large and readable.
- The metrics stack one per row.
- The alerts wrap cleanly.
- The filter chips are usable by touch.
- No console errors.

Problems:

- **The purchase table is 883 px wide in a 357 px box.** The first
  screen of the table shows Flower, In stock and part of Forecast.
  The forecast cells in that partly visible column render blank.
  **The order quantity, packs, cost and delivery columns are
  off-screen.** Swiping sideways reveals them, but then **the Flower
  column scrolls away**, so the order rows no longer show which flower
  they belong to. Evidence: mobile-390-2-recommended-purchases.webp and
  mobile-390-3-purchases-scrolled-right.webp.
- The four stacked metric cards push the purchase table to about 1.2
  screens down, so the owner must scroll before seeing any order.
  Evidence: mobile-390-1-top.webp.
- The table toolbar (eye, download, search and fullscreen icons)
  covers the end of the "Recommended purchases" heading.
- The chart legend is cut off at the right ("D" for Daisy), and the
  x-axis labels only every other day. Evidence: mobile-390-4-chart.webp.

### 8. Browser console

The console had **0 messages**: no errors, warnings or logs. This
held for every load, the filter interactions and the mobile reload.

### 9. Page loading time

| Measurement | Result |
|---|---|
| Server response time (first byte) | 11 ms |
| Largest content painted (LCP), performance trace, cache bypassed | 1.30 s |
| Layout-shift score (CLS) | 0.13 |
| First (cold) load: page ready / metrics visible | 3.8 s / 4.6 s |
| Repeat loads (2 runs): page ready | 0.65–0.91 s |
| Repeat loads: four metrics visible | 2.3–2.8 s |
| Repeat loads: whole page rendered | 2.8–3.1 s |
| Download size, first load | about 2.6 MB in 136 files (Streamlit's own scripts) |

Streamlit loads the page frame first and then fills in the data, so
the times until the numbers appear are the ones that matter to the
owner. Around 3 seconds on repeat visits is acceptable for a local
weekly planning tool.

The cold load includes the browser starting up and fetching Streamlit
scripts for the first time. These are lab measurements on one laptop,
not field data.

## Screenshots (work/mcp-testing/)

| File | Shows |
|---|---|
| desktop-1-metrics-and-purchases.webp | Data dates, filter, four metrics, recommended purchases |
| desktop-2-expiration-and-shortages.webp | Expiration risk table, tulip waste alert, shortage alerts |
| desktop-3-chart-and-forecast-table.webp | Daily demand chart and expanded forecast table |
| desktop-4-limitations.webp | "About these numbers" and source footer |
| desktop-5-filter-tulip-only.webp | Tulip-only metrics and tables |
| desktop-6-filter-tulip-chart-and-table.webp | Tulip-only chart and forecast table |
| mobile-390-1-top.webp | Mobile top: dates, filter, stacked metrics |
| mobile-390-2-recommended-purchases.webp | Mobile purchase table: order columns off-screen |
| mobile-390-3-purchases-scrolled-right.webp | Same table scrolled right: Flower column gone |
| mobile-390-4-chart.webp | Mobile chart: legend cut off |
| mobile-390-5-shortage-alerts.webp | Mobile shortage alerts |

## Recommended Usability Improvements (not implemented; awaiting approval)

### 1. A phone-friendly "What to order" list

**Proposed change:** at narrow widths, show the purchases as a compact
list, one card or line per flower, for example:

> "Rose: order 100 (10 packs of 10), $650.00, arrives Wed 23 Dec"

Alternatively, put the Flower column first and keep it fixed, followed
by Order, Cost and Delivery, with stock and forecast after them.

**Why it helps:** the owner most likely checks or places the order from
a phone, at the counter or on a supplier call. Today the order
quantities are hidden off-screen on a phone, and when revealed they
lose their flower names. The owner could misread which quantity
belongs to which flower. This is the most important decision on the
page.

### 2. A clear holiday warning for weeks that contain a holiday

**Proposed change:** when the planning period includes a public
holiday, show a banner above the purchase table, for example:

> "This week includes Christmas Eve and Christmas Day. The forecast is
> based on the previous four non-holiday weeks, and 11 sell-out days
> last week were left out, so demand is probably higher than shown.
> Use your own judgment before ordering."

This would be a display warning only. The forecast and order rules
would not change.

**Why it helps:**

- Christmas is the biggest sales risk in this plan.
- The current note mentions only Thanksgiving and sits at the bottom
  of the page.
- A visible warning where the decision is made helps the owner avoid
  running out on the busiest days of the year.

### 3. Polish alert wording and hide developer controls

**Proposed changes:**

- Fix "relies on", and show leftover bunches with 2 decimals.
- Show whole stock counts without ".00".
- Use a friendly date for the "loaded" footer.
- Hide Streamlit's "Deploy" button and developer menu items (Streamlit
  setting `client.toolbarMode = "viewer"`).

**Why it helps:**

- Small inconsistencies make a planning tool look less trustworthy.
- "19.00 bunches" can suggest part bunches.
- The Deploy button is meaningless to a shop owner, and clicking it
  could start a publishing flow that the project rules say needs owner
  approval.

## Other Observations (lower priority)

- The chart legend keeps all five flowers when filtered.
- The forecast-table section closes after each filter change.
- There is a 0.13 layout shift while loading.
- On mobile, the chart x-axis shows every other day, and the table
  toolbar overlaps the heading.

## Limitations of This Test

- The tests were automated through Chrome DevTools MCP on one machine,
  using Chrome 158 and an emulated 390 px phone. No real phone and no
  other browsers were tested.
- No outside user has tried the dashboard yet. AGENTS.md requires
  feedback from someone outside the project.
- Load times are lab measurements on a local server.
- The table cells are drawn as images (canvas), so their values were
  read from the accessibility snapshot and the screenshots.

---

# After Approved Changes (Decision 63)

- Date: 2026-12-01
- Tester: Claude Code, using Chrome DevTools MCP (same setup as above)
- Before screenshots: work/mcp-testing/*.webp, kept unchanged
- After screenshots: work/mcp-testing/after/

The owner approved the three recommendations plus a chart-legend fix.
Only presentation changed:

- app.py
- .streamlit/config.toml (`client.toolbarMode = "viewer"`)
- checks/verify_dashboard.py

Forecast and order calculations, data and the database were not
changed:

- validate_clean_data 28/28
- verify_forecast 0 mismatches
- verify_orders 92/92
- verify_database 22/22
- Raw files, cleaned data, outputs, the database and all files in
  work/runs/ were unchanged (SHA-256).

## What Changed

| Area | Before | After |
|---|---|---|
| Order on a phone | Order, cost and delivery off-screen; Flower column scrolled away | "What to order" cards: flower, bunches, packs, cost, delivery. Table reordered (Order next to Flower) with Flower pinned |
| Holiday risk | Generic note at the bottom mentioning Thanksgiving | Warning above the purchases: "Holiday demand window: Christmas season (Mon 14 Dec to Thu 24 Dec). It covers Tue 22 Dec to Thu 24 Dec of this plan…", plus "no holiday increase" and last week's 11 sell-out days |
| Alert grammar | "The 1 day in between rely on 4.5 leftover bunches" | "Sales on Tue 29 Dec rely on 4.50 leftover bunches" |
| Decimals | Mixed (4.5, 0, 0.59) | Forecast-based quantities always 2 decimals (4.50, 0.00, 0.59) |
| Current stock | 19.00 | 19 |
| Footer date | 2026-12-01T17:16:45 | Tue 1 Dec 2026 at 17:16 |
| Deploy button | Visible | Hidden (also Rerun and Clear cache); only the viewer menu remains |
| Chart legend | All five flowers always, cut off on mobile ("D") | Only the selected flowers, wrapping HTML legend; one flower named in a caption |
| Chart days on mobile | Every other day labelled | All 7 days, two-line labels ("Tue / 22 Dec") |
| Metrics on mobile | One per row; "Recommended purchases" at 1,042 px | 2 x 2 grid with wrapping labels; heading at 738 px |

## Results by Check

| # | Check | Before | After |
|---|---|---|---|
| 1 | Loads | Pass | Pass (136 local requests, 0 failed, 0 non-local) |
| 2 | Key metrics match run-2026-12-21 | Pass | Pass: 291 bunches, $1,467.25, 375.66, 0.59 |
| 3 | Purchases first | Pass | Pass: metrics, then the holiday warning, then "What to order", then the table |
| 4 | Labels and dates | Pass with minor issues | Pass: issues a–g fixed, except g (tab title "Streamlit" during loading, which comes from Streamlit) |
| 5 | Filter and forecast table | Pass | Pass. Rose + Lily: 135 bunches (100 + 35), $921.25, 158.91, 0.00 waste; cards and legend show only Rose and Lily; holiday warning gives 6 sell-out days (Rose 3 + Lily 3, matching the database) |
| 6 | Desktop readability | Pass | Pass |
| 7 | Mobile (390 px) | Partial | **Pass**: no page-level sideways scroll; order details readable without swiping; Flower stays visible when the table scrolls; legend fits (right edge 374 of 390 px); no cut-off metric labels |
| 8 | Console | 0 messages | 0 messages on every current page, desktop and mobile. (Errors kept from an earlier page appeared while the dashboard server was restarted to apply the config change; they were not produced by the app.) |
| 9 | Load time | See below | See below |

checks/verify_dashboard.py:

- 28 of 28 pass on the new dashboard (17 checks before, 11 added).
- The same 28 checks run against the original app.py: 18 pass and
  10 fail, all of them new checks. So the new checks detect the old
  problems.
- Outputs: verify_dashboard_after.txt and
  verify_dashboard_new_checks_on_original_app.txt.

The freshness test now moves the copied run's planning period forward
a week (29 Dec to 4 Jan), so it also confirms that **no** holiday
warning appears outside a holiday window.

## Load Time and Layout Stability

| Measurement | Before | After |
|---|---|---|
| LCP, performance trace (cache bypassed) | 1.30 s (first byte 11 ms) | 2.39 s (first byte 80 ms); a first trace right after the server restart measured 5.97 s with a 1.6 s first byte and was treated as a cold-server outlier |
| Repeat loads: first order information visible | metrics 2.3–2.8 s | "What to order" list 1.6–2.5 s; metrics 2.3–4.5 s |
| Repeat loads: whole page rendered | 2.8–3.1 s | 2.6–4.5 s |
| Layout-shift score (CLS) | 0.13 | **0.22** |

**The layout shift got worse.** The original shift of the page
container (0.13) is unchanged. A second shift (0.09) now happens as
the holiday warning, the order cards and the tables appear one after
another during Streamlit's progressive rendering. The page moves
visibly once more while loading. The score is in Google's "needs
improvement" band (0.1–0.25), not "poor".

Timings come from only two or three loads on a laptop, so the
differences in load time are within run-to-run variation.

## After Screenshots (work/mcp-testing/after/)

| File | Shows |
|---|---|
| desktop-1-top-and-holiday-warning.webp | No Deploy button, metrics, holiday warning |
| desktop-2-what-to-order-and-table.webp | Five order cards, reordered table with whole-bunch stock |
| desktop-3-shortage-alerts-and-chart.webp | Corrected alert wording, new legend |
| desktop-4-chart-and-footer.webp | Chart with two-line day labels |
| desktop-5-filter-rose-lily.webp | Rose + Lily filter: cards, table and warning |
| mobile-390-1-top.webp | Mobile top with 2 x 2 metrics |
| mobile-390-2-metrics-holiday-and-order-list.webp | Wrapped metric labels, holiday warning, first order card |
| mobile-390-3-what-to-order.webp | All five order cards on a phone |
| mobile-390-4-table-scrolled-flower-pinned.webp | Table scrolled right with Flower pinned |
| mobile-390-5-chart.webp | Full legend and all seven day labels |

## Remaining Issues

- The layout-shift score rose to 0.22 (see above).
- The pinned Flower column is drawn in Streamlit's muted grey, the
  same styling as an index column.
- The table toolbar (download, search and similar icons) still
  overlaps nearby content on touch screens.
- The partly visible column of a wide table draws blank cells until
  it is scrolled. This is Streamlit's table renderer.
- "Show the daily forecast as a table" still closes after a filter
  change.
- The holiday windows are the documented 2026 windows, copied in
  app.py. They must be updated for other years.
- The browser tab briefly shows "Streamlit" while loading.
- Not yet tested on a real phone or by someone outside the project.
