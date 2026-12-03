"""Petal & Stem weekly ordering dashboard (Streamlit).

Reads verified results from the local SQLite database (data/petal_and_stem.db)
and shows the latest verified workflow run. It never reads the output CSV files
and contains no hardcoded results. It only presents results: no forecasting or
purchasing calculation happens here.

    .venv\\Scripts\\streamlit run app.py

Data source (Decision 9: local SQLite first; optional cloud MySQL bonus):
  - SQLite (default): used when Streamlit secrets are absent or DATA_SOURCE = "sqlite".
  - MySQL: set DATA_SOURCE = "mysql" plus the MYSQL_* settings in Streamlit secrets
    (.streamlit/secrets.toml locally, the Secrets box on Streamlit Community Cloud).
    The same names are used in .env by the scripts. One cached, read-only-use
    connection over TLS with the certificate and host name verified
    (scripts/mysql_config.py). Only SELECT statements are run.

Set PETAL_DB to use a different SQLite file (used by tests; forces SQLite), or
PETAL_DATA_SOURCE to override DATA_SOURCE.
"""

import html
import os
import sqlite3
import sys
import threading
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("PETAL_DB", ROOT / "data" / "petal_and_stem.db"))

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
PLURAL = {"Rose": "Roses", "Tulip": "Tulips", "Lily": "Lilies", "Carnation": "Carnations",
          "Daisy": "Daisies"}
# Validated reference categorical palette, slots 1-5 in fixed order. Each flower keeps
# its color when the filter changes.
FLOWER_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
COLOR_OF = dict(zip(FLOWERS, FLOWER_COLORS))

# Known holiday demand windows, as documented in notes/synthetic-assumptions.md
# ("Holiday Demand Increases"). Used only to show a warning; they do not change any
# forecast or order (Decision 63).
HOLIDAY_WINDOWS = [
    ("Father's Day", date(2026, 6, 19), date(2026, 6, 21)),
    ("Independence Day", date(2026, 7, 2), date(2026, 7, 4)),
    ("Thanksgiving", date(2026, 11, 23), date(2026, 11, 26)),
    ("Christmas season", date(2026, 12, 14), date(2026, 12, 24)),
]


# ---------------------------------------------------------------- data

def secret_settings() -> dict:
    """Top-level Streamlit secrets as a plain dict ({} when there is no secrets file)."""
    try:
        return {key: st.secrets[key] for key in st.secrets.keys()}
    except Exception:  # no secrets file: local SQLite use
        return {}


SECRETS = secret_settings()
SOURCE = (os.environ.get("PETAL_DATA_SOURCE")
          or ("sqlite" if "PETAL_DB" in os.environ else str(SECRETS.get("DATA_SOURCE") or "sqlite"))
          ).strip().lower()


def read_latest(query, mark: str):
    """Latest verified run through query(sql, params) -> DataFrame; mark is the placeholder."""
    run = query("SELECT * FROM workflow_runs WHERE status = 'verified' "
                "ORDER BY history_end_date DESC, loaded_at DESC LIMIT 1", ())
    if run.empty:
        return None
    end = run.loc[0, "history_end_date"]
    orders = query(f"SELECT * FROM order_recommendations WHERE history_end_date = {mark}", (end,))
    forecasts = query(f"SELECT * FROM demand_forecasts WHERE history_end_date = {mark}", (end,))
    week_start = (date.fromisoformat(end) - timedelta(days=6)).isoformat()
    sellouts = query("SELECT sale_date, flower_type FROM sales_clean "
                     f"WHERE stockout = 'Yes' AND sale_date BETWEEN {mark} AND {mark}",
                     (week_start, end))
    return run, orders, forecasts, sellouts


@st.cache_data(show_spinner=False)
def load_results(db_path: str, db_modified: float):
    """Load the latest verified run. db_modified makes the cache refresh after each update."""
    conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    try:
        loaded = read_latest(lambda sql, params: pd.read_sql_query(sql, conn, params=params), "?")
    finally:
        conn.close()
    return shape_results(loaded)


# MySQL (optional cloud bonus). pymysql is imported only when DATA_SOURCE = "mysql".

def _mysql_alive(resource) -> bool:
    try:
        with resource["lock"]:
            resource["conn"].ping(reconnect=False)
        return True
    except Exception:
        return False  # Streamlit then opens a fresh verified connection


def _mysql_close(resource) -> None:
    try:
        resource["conn"].close()
    except Exception:
        pass


@st.cache_resource(show_spinner=False, validate=_mysql_alive, on_release=_mysql_close)
def mysql_connection():
    """One shared connection for all sessions; the lock serialises its use."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from mysql_config import connect
    # autocommit: each SELECT sees the latest committed results, not an old snapshot.
    conn = connect(settings=SECRETS, autocommit=True)
    return {"conn": conn, "lock": threading.Lock()}


def _plain(value):
    """MySQL types -> the same Python types SQLite returns (ISO date text, float)."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def mysql_query(sql: str, params=()) -> pd.DataFrame:
    resource = mysql_connection()
    with resource["lock"]:
        with resource["conn"].cursor() as cur:
            cur.execute(sql, params)
            columns = [d[0] for d in cur.description]
            rows = cur.fetchall()
    return pd.DataFrame([[_plain(v) for v in row] for row in rows], columns=columns)


@st.cache_data(show_spinner=False)
def load_results_mysql(version: tuple):
    """Load the latest verified run; version changes whenever a run is loaded."""
    return shape_results(read_latest(mysql_query, "%s"))


def load_from_mysql():
    """Return results from MySQL, or show a safe error (no credentials) and stop."""
    try:
        version = tuple(mysql_query("SELECT COUNT(*), MAX(loaded_at) FROM workflow_runs "
                                    "WHERE status = 'verified'").iloc[0])
        return load_results_mysql(version)
    except SystemExit as problem:  # mysql_config.ConnectionProblem: message has no credentials
        message = str(problem)
    except Exception as error:  # MySQL messages can contain the user name: show the code only
        code = error.args[0] if getattr(error, "args", None) else type(error).__name__
        message = f"database error {code}"
    st.error(f"The cloud database could not be reached, so no results are shown. ({message})")
    st.stop()


def shape_results(loaded):
    if loaded is None:
        return None
    run, orders, forecasts, sellouts = loaded
    order_key = {f: i for i, f in enumerate(FLOWERS)}
    orders = orders.sort_values("flower_type", key=lambda s: s.map(order_key)).reset_index(drop=True)
    return {"run": run.iloc[0].to_dict(), "orders": orders, "forecasts": forecasts,
            "sellouts": sellouts}


def nice_date(iso) -> str:
    d = date.fromisoformat(str(iso))
    return f"{d:%a} {d.day} {d:%b %Y}"


def short_date(iso) -> str:
    d = date.fromisoformat(str(iso))
    return f"{d:%a} {d.day} {d:%b}"


def nice_datetime(iso) -> str:
    d = datetime.fromisoformat(str(iso))
    return f"{d:%a} {d.day} {d:%b %Y} at {d:%H:%M}"


def bunches(value: float) -> str:
    """Forecast-based quantities (demand, waste, leftovers): always 2 decimals."""
    return f"{value:,.2f}"


def join_days(days) -> str:
    days = [short_date(d) for d in days]
    return days[0] if len(days) == 1 else ", ".join(days[:-1]) + " and " + days[-1]


def holiday_overlaps(start: date, end: date):
    """Known holiday windows that overlap the planning period, with the overlapping days."""
    hits = []
    for name, first, last in HOLIDAY_WINDOWS:
        lo, hi = max(start, first), min(end, last)
        if lo <= hi:
            hits.append((name, first, last, lo, hi))
    return hits


# ---------------------------------------------------------------- page

st.set_page_config(page_title="Petal & Stem | Weekly Orders", page_icon="🌷", layout="wide")

st.markdown(
    """
    <style>
      .ps-brand { display:flex; align-items:center; gap:0.75rem; margin:0.25rem 0 0.25rem; }
      .ps-brand svg { flex:none; }
      .ps-brand h1 { font-size:2rem; margin:0; padding:0; color:#7a2e4b; letter-spacing:0.01em; }
      .ps-brand p { margin:0; color:#5b5b5b; font-size:0.95rem; }
      .ps-dates { display:flex; flex-wrap:wrap; gap:0.5rem 1.5rem; padding:0.6rem 0.9rem;
                  border:1px solid #ecdfe3; border-radius:0.5rem; background:#ffffff;
                  font-size:0.92rem; color:#333333; margin-bottom:0.5rem; }
      .ps-dates b { color:#7a2e4b; font-weight:600; }
      div[data-testid="stMetric"] { background:#ffffff; border:1px solid #ecdfe3;
                  border-radius:0.5rem; padding:0.75rem 1rem; }
      /* "What to order" list: one card per flower; cards wrap to one per row on phones. */
      .ps-order-title { font-size:1.05rem; font-weight:600; color:#262626; margin:0.25rem 0 0.5rem; }
      .ps-order { list-style:none; margin:0 0 1rem; padding:0; display:grid; gap:0.6rem;
                  grid-template-columns:repeat(auto-fit, minmax(13rem, 1fr)); }
      /* !important overrides Streamlit's own markdown list spacing. */
      .ps-order > li.ps-card { background:#ffffff; border:1px solid #ecdfe3; border-radius:0.5rem;
                 padding:0.65rem 0.9rem !important; margin:0 !important; }
      .ps-card-top { display:flex; align-items:baseline; justify-content:space-between;
                     gap:0.5rem; flex-wrap:wrap; }
      .ps-flower { display:flex; align-items:center; gap:0.45rem; font-weight:600;
                   color:#262626; font-size:1rem; }
      .ps-dot { width:0.7rem; height:0.7rem; border-radius:50%; flex:none; }
      .ps-qty { font-size:1.2rem; font-weight:600; color:#262626; }
      .ps-detail { color:#444444; font-size:0.92rem; margin-top:0.15rem; }
      /* Chart legend as wrapping HTML so it stays readable on narrow screens. */
      .ps-legend { list-style:none; display:flex; flex-wrap:wrap; gap:0.35rem 1.1rem;
                   margin:0 0 0.25rem; padding:0; font-size:0.92rem; color:#333333; }
      .ps-legend > li { display:flex; align-items:center; gap:0.4rem; margin:0 !important;
                        padding:0 !important; }
      @media (max-width: 640px) {
        .ps-brand h1 { font-size:1.6rem; }
        /* Four key figures as a 2 x 2 grid on phones, so "What to order" comes sooner. */
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) {
          flex-direction:row !important; flex-wrap:wrap !important; gap:0.5rem !important; }
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"])
          > div[data-testid="stColumn"] {
          flex:1 1 calc(50% - 0.25rem) !important; width:calc(50% - 0.25rem) !important;
          min-width:calc(50% - 0.25rem) !important; }
        div[data-testid="stMetric"] { padding:0.45rem 0.7rem; height:100%; }
        div[data-testid="stMetricValue"] { font-size:1.25rem; }
        /* Let labels wrap instead of being cut off ("Estimated purchasi..."). */
        [data-testid="stMetricLabel"] .stMarkdownEllipsis,
        [data-testid="stMetricLabel"] p {
          white-space:normal !important; overflow:visible !important;
          text-overflow:clip !important; }
      }
    </style>
    <div class="ps-brand">
      <svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true">
        <g transform="translate(22 20)">
          <ellipse rx="6" ry="10" cy="-8" fill="#e8a3b8"/>
          <ellipse rx="6" ry="10" cy="-8" fill="#d97a9a" transform="rotate(72)"/>
          <ellipse rx="6" ry="10" cy="-8" fill="#e8a3b8" transform="rotate(144)"/>
          <ellipse rx="6" ry="10" cy="-8" fill="#d97a9a" transform="rotate(216)"/>
          <ellipse rx="6" ry="10" cy="-8" fill="#e8a3b8" transform="rotate(288)"/>
          <circle r="4.5" fill="#f2c14e"/>
        </g>
        <path d="M22 30 V43" stroke="#6b8f5e" stroke-width="2.5" stroke-linecap="round"/>
      </svg>
      <div><h1>Petal &amp; Stem</h1><p>Weekly flower ordering planner</p></div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.info("**Synthetic demonstration data.** All sales, inventory, and supplier figures are "
        "invented for a class project. They do not describe a real flower shop.", icon="ℹ️")

if SOURCE == "mysql":
    data = load_from_mysql()
    SOURCE_LABEL = "cloud MySQL database"
elif SOURCE == "sqlite":
    if not DB.exists():
        st.error("No results database found. Run the workflow and `python scripts/update_database.py` "
                 "first, then reload this page.")
        st.stop()
    data = load_results(str(DB), DB.stat().st_mtime)
    SOURCE_LABEL = f"local database ({DB.name})"
else:
    st.error('DATA_SOURCE must be "sqlite" or "mysql".')
    st.stop()
if data is None:
    st.error("The database has no verified results yet. Run the workflow, then reload this page.")
    st.stop()

run, all_orders, all_forecasts = data["run"], data["orders"], data["forecasts"]
first = all_orders.loc[0]
plan_start = date.fromisoformat(str(first["forecast_start"]))
plan_end = date.fromisoformat(str(first["forecast_end"]))

st.markdown(
    f"""<div class="ps-dates">
      <span>Inventory counted: <b>{nice_date(first['snapshot_date'])}</b></span>
      <span>Sales data through: <b>{nice_date(run['history_end_date'])}</b></span>
      <span>Planning period: <b>{short_date(first['forecast_start'])} to
        {nice_date(first['forecast_end'])}</b></span>
    </div>""",
    unsafe_allow_html=True,
)

selected = st.multiselect("Flowers shown", FLOWERS, default=FLOWERS,
                          help="Filters every figure, table, and chart below.")
if not selected:
    st.warning("Select at least one flower to see results.")
    st.stop()

orders = all_orders[all_orders["flower_type"].isin(selected)].reset_index(drop=True)
forecasts = all_forecasts[all_forecasts["flower_type"].isin(selected)]
scope = "all flowers" if len(selected) == len(FLOWERS) else ", ".join(PLURAL[f] for f in selected)

# ---------------------------------------------------------------- key figures

total_order = int(orders["recommended_bunches"].sum())
total_packs = int(orders["recommended_packs"].sum())
total_cost = float(orders["estimated_order_cost"].sum())
total_demand = float(orders["forecast_demand_7d"].sum())
waste_existing = float(orders["expected_waste_existing"].sum())
waste_new = float(orders["expected_waste_new_order"].sum())
waste_total = float(orders["expected_waste_total"].sum())

m1, m2, m3, m4 = st.columns(4)
m1.metric("Recommended order", f"{total_order:,} bunches",
          help=f"{total_packs} supplier packs in total, for {scope}.")
m2.metric("Estimated purchasing cost", f"${total_cost:,.2f}",
          help="Recommended bunches x wholesale cost per bunch.")
m3.metric("Forecast weekly demand", f"{bunches(total_demand)} bunches",
          help="Expected sales over the 7-day planning period.")
m4.metric("Total expected waste", f"{bunches(waste_total)} bunches",
          help=f"{bunches(waste_existing)} from current stock + {bunches(waste_new)} from the "
               f"new order.")
st.caption(f"Totals for {scope}.")

# ---------------------------------------------------------------- purchases

st.subheader("Recommended purchases")

# Holiday warning (display only; the forecast and orders are unchanged).
holidays = holiday_overlaps(plan_start, plan_end)
if holidays:
    sellouts = data["sellouts"]
    sellouts = sellouts[sellouts["flower_type"].isin(selected)]
    parts = []
    for name, w_first, w_last, lo, hi in holidays:
        days = [lo + timedelta(days=i) for i in range((hi - lo).days + 1)]
        span = (f"{short_date(lo)} to {short_date(hi)}" if len(days) > 2 else join_days(days))
        parts.append(f"**Holiday demand window: {name} ({short_date(w_first)} to "
                     f"{short_date(w_last)}).** It covers {span} of this plan.")
    message = (" ".join(parts) + " The forecast cannot anticipate holiday demand, so sales on "
               "these days are likely higher than shown. The quantities below include no "
               "holiday increase; adjust them with your own judgment.")
    if len(sellouts):
        message += (f" Last week also had {len(sellouts)} sell-out "
                    f"day{'s' if len(sellouts) != 1 else ''} for these flowers, which the "
                    "forecast leaves out.")
    st.warning(message, icon="📅")

cards = []
for _, o in orders.iterrows():
    flower = html.escape(str(o["flower_type"]))
    order_n, packs, size = (int(o["recommended_bunches"]), int(o["recommended_packs"]),
                            int(o["pack_size"]))
    if order_n:
        qty = f"{order_n:,} bunches"
        detail = (f"{packs} pack{'s' if packs != 1 else ''} of {size} &middot; "
                  f"${float(o['estimated_order_cost']):,.2f}")
        arrival = f"Arrives {nice_date(o['delivery_date'])}"
    else:
        qty, detail, arrival = "No order", "Current stock covers the forecast", ""
    cards.append(
        f'<li class="ps-card"><div class="ps-card-top">'
        f'<span class="ps-flower"><span class="ps-dot" style="background:{COLOR_OF[o["flower_type"]]}">'
        f'</span>{flower}</span><span class="ps-qty">{qty}</span></div>'
        f'<div class="ps-detail">{detail}</div>'
        + (f'<div class="ps-detail">{arrival}</div>' if arrival else "") + "</li>")
st.markdown('<div class="ps-order-title">What to order</div>'
            f'<ul class="ps-order" aria-label="What to order">{"".join(cards)}</ul>',
            unsafe_allow_html=True)

stock = orders["current_inventory"].astype(float)
purchase_table = pd.DataFrame({
    "Flower": orders["flower_type"],
    "Order (bunches)": orders["recommended_bunches"].astype(int),
    "Supplier packs": [f"{int(p)} x {int(s)}" for p, s in
                       zip(orders["recommended_packs"], orders["pack_size"])],
    "Estimated cost": orders["estimated_order_cost"],
    "Expected delivery": [nice_date(d) for d in orders["delivery_date"]],
    "In stock now (bunches)": stock,
    "Forecast demand, 7 days (bunches)": orders["forecast_demand_7d"],
})
st.dataframe(
    purchase_table, hide_index=True, width="stretch",
    column_config={
        "Flower": st.column_config.TextColumn(pinned=True),
        # Inventory is counted in whole bunches; decimals are shown only if a count ever
        # has a fraction.
        "In stock now (bunches)": st.column_config.NumberColumn(
            format="%d" if (stock % 1 == 0).all() else "%.2f"),
        "Forecast demand, 7 days (bunches)": st.column_config.NumberColumn(format="%.2f"),
        "Estimated cost": st.column_config.NumberColumn(format="$%.2f"),
        "Supplier packs": st.column_config.TextColumn(help="Number of packs x bunches per pack"),
    },
)
st.caption("Orders cover forecast demand from delivery to the end of the planning period, "
           "rounded up to whole supplier packs. No extra safety stock is included. "
           "These are recommendations only; no orders are placed.")

# ---------------------------------------------------------------- expiration

st.subheader("Expiration risk")
# Plain-language reason for the waste figure (Decision 64). Every number below is read
# from the stored results; nothing is recalculated.
stock_now = float(orders["usable_inventory"].sum())
stock_sold = float(orders["existing_stock_sold"].sum())
pack_extra = float(orders["pack_rounding_excess"].sum())
stock_text = f"{stock_now:,.0f}" if stock_now % 1 == 0 else bunches(stock_now)
if round(waste_existing, 2) == 0:
    stock_line = (f"**Current stock:** all {stock_text} bunches in stock are forecast to sell "
                  f"before they expire. That is only {stock_now / total_demand:.0%} of this "
                  f"week's forecast demand ({bunches(total_demand)} bunches), and the oldest "
                  f"stock is sold first.")
else:
    stock_line = (f"**Current stock:** {bunches(stock_sold)} of {stock_text} bunches in stock "
                  f"are forecast to sell; {bunches(waste_existing)} may expire first.")
if round(waste_new, 2) == 0:
    rounding_end = "all of them are still usable after the planning period."
else:
    rounding_end = (f"{bunches(waste_new)} may expire unsold and the rest are still usable "
                    f"after {nice_date(first['forecast_end'])}.")
st.info(
    f"**Why expected waste is {bunches(waste_total)} bunches**\n\n"
    f"- {stock_line}\n"
    f"- **New order:** orders cover forecast demand only, rounded up to whole supplier "
    f"packs, with no safety stock. Rounding adds {bunches(pack_extra)} extra bunches; "
    f"{rounding_end}\n"
    f"- **Caution:** waste will be higher if sales fall short of the forecast.",
    icon="💡")
waste_table = pd.DataFrame({
    "Flower": orders["flower_type"],
    "From current stock (bunches)": orders["expected_waste_existing"],
    "From new order (bunches)": orders["expected_waste_new_order"],
    "Total expected waste (bunches)": orders["expected_waste_total"],
})
st.dataframe(waste_table, hide_index=True, width="stretch",
             column_config={"Flower": st.column_config.TextColumn(pinned=True),
                            **{c: st.column_config.NumberColumn(format="%.2f")
                               for c in waste_table.columns[1:]}})
risk_notes = []
for _, o in orders.iterrows():
    name = PLURAL[o["flower_type"]]
    if o["expected_waste_existing"] > 0:
        risk_notes.append(f"**{name}, current stock:** {bunches(o['expected_waste_existing'])} "
                          f"bunches may expire before they sell ({o['waste_detail']}).")
    if o["expected_waste_new_order"] > 0:
        risk_notes.append(
            f"**{name}, new order:** {bunches(o['expected_waste_new_order'])} extra bunches from "
            f"rounding up to packs of {int(o['pack_size'])} may expire unsold on "
            f"{nice_date(o['new_stock_last_usable_date'])} ({int(o['shelf_life_days'])}-day "
            f"shelf life).")
if risk_notes:
    for note in risk_notes:
        st.warning(note, icon="⚠️")
else:
    st.success("No expected waste for the selected flowers.", icon="✅")

# ---------------------------------------------------------------- shortages

st.subheader("Shortage alerts")
alerts = 0
for _, o in orders.iterrows():
    name = PLURAL[o["flower_type"]]
    if o["pre_delivery_shortage"] > 0:
        alerts += 1
        st.error(f"**{name}, before delivery:** about {bunches(o['pre_delivery_shortage'])} "
                 f"bunches short before the order arrives on {nice_date(o['delivery_date'])}.",
                 icon="🚨")
    if o["shelf_life_gap_demand"] > 0:
        alerts += 1
        st.error(f"**{name}, after new stock expires:** about "
                 f"{bunches(o['shelf_life_gap_demand'])} bunches of demand after "
                 f"{nice_date(o['new_stock_last_usable_date'])}.", icon="🚨")
    if int(o["days_between_cycles"]) > 0:
        alerts += 1
        next_order = date.fromisoformat(str(o["next_order_date"]))
        gap = [next_order + timedelta(days=i) for i in range(1, int(o["days_between_cycles"]) + 1)]
        st.warning(
            f"**{name}, between weekly deliveries:** next week's order (placed "
            f"{nice_date(o['next_order_date'])}) arrives {nice_date(o['next_delivery_date'])}. "
            f"Sales on {join_days(gap)} rely on {bunches(o['carryover_after_horizon'])} "
            f"leftover bunches and may run short.",
            icon="⚠️")
if alerts == 0:
    st.success("No shortages expected for the selected flowers.", icon="✅")
else:
    st.caption("Shortages between weekly deliveries are outside this week's plan. They happen "
               "when the supplier lead time is longer than one day.")

# ---------------------------------------------------------------- chart

st.subheader("Projected daily demand")
chart_data = forecasts.assign(
    Day=[short_date(d) for d in forecasts["forecast_date"]],
    Flower=forecasts["flower_type"],
    Bunches=forecasts["forecast_bunches"].astype(float),
)
day_order = [short_date(d) for d in sorted(all_forecasts["forecast_date"].unique())]
shown = [f for f in FLOWERS if f in selected]
# The legend lists only the selected flowers. It is HTML so it wraps on narrow screens;
# a single flower needs no legend, so a caption names it instead.
if len(shown) > 1:
    items = "".join(f'<li><span class="ps-dot" style="background:{COLOR_OF[f]}"></span>{f}</li>'
                    for f in shown)
    st.markdown(f'<ul class="ps-legend" aria-label="Chart legend">{items}</ul>',
                unsafe_allow_html=True)
else:
    st.caption(f"Forecast for {PLURAL[shown[0]]}.")
color = alt.Color("Flower:N", scale=alt.Scale(domain=shown, range=[COLOR_OF[f] for f in shown]),
                  sort=shown, legend=None)
base = alt.Chart(chart_data).encode(
    # Two-line day labels ("Tue" / "22 Dec") so all seven days fit on a phone.
    x=alt.X("Day:N", sort=day_order, title=None,
            axis=alt.Axis(labelAngle=0, grid=False, labelOverlap=False,
                          labelExpr="[slice(datum.label, 0, 3), slice(datum.label, 4)]")),
    y=alt.Y("Bunches:Q", title="Forecast demand (bunches)",
            axis=alt.Axis(gridColor="#ececec", domain=False, tickCount=5)),
    color=color,
    tooltip=[alt.Tooltip("Flower:N"), alt.Tooltip("Day:N"),
             alt.Tooltip("Bunches:Q", format=".2f", title="Forecast (bunches)")],
)
chart = (base.mark_line(strokeWidth=2)
         + base.mark_point(size=70, filled=True, stroke="#ffffff", strokeWidth=2, opacity=1))
st.altair_chart(chart.properties(height=320), width="stretch")
with st.expander("Show the daily forecast as a table"):
    table = (chart_data.pivot_table(index="Flower", columns="Day", values="Bunches")
             .reindex(index=shown, columns=day_order))
    st.dataframe(table.style.format("{:.2f}"), width="stretch")

# ---------------------------------------------------------------- limitations

st.subheader("About these numbers")
# Essential limitations stay visible; the details are collapsible (Decision 64).
st.markdown(
    "**Key limits:** synthetic data from a simulated shop · forecasts are estimates that may "
    "underestimate holiday demand and do not guarantee future sales · no safety stock · "
    "recommendations only; no orders are placed.")
with st.expander("How the forecast works and other details"):
    st.markdown(
        """
- **Synthetic data.** Every figure comes from a simulated shop created for a class project.
- **How demand is forecast.** For each flower and day, the forecast is the average sales on the
  same weekday over the previous four weeks. Days when a flower sold out are left out, because
  sales on those days understate demand.
- **Holidays can distort forecasts.** Recent holiday sales (such as Thanksgiving week) can push
  forecasts up, and the method cannot anticipate an upcoming holiday, so it may underestimate
  holiday demand. A warning appears above the recommended purchases when the planning period
  overlaps a known holiday demand window.
- **No guarantee.** Forecasts are estimates and do not guarantee future sales.
- **Orders cover one week.** No safety stock is included, and shortages are possible between
  weekly deliveries.
- **Recommendations only.** The planner never places supplier orders.
"""
    )
st.caption(f"Results from verified workflow run {run['run_id']}, loaded "
           f"{nice_datetime(run['loaded_at'])}. Source: {SOURCE_LABEL}.")
