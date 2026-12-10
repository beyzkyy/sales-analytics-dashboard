"""Sales Analytics Dashboard – Streamlit entry point.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard import charts
from dashboard.charts import money
from dashboard.data import DEFAULT_DATA_PATH, REQUIRED_COLUMNS, DataValidationError, Filters, apply_filters, load_sales
from dashboard.metrics import choose_frequency, compute_kpis, pct_change, previous_period, revenue_by, revenue_over_time, top_products

st.set_page_config(page_title="Sales Analytics Dashboard", page_icon="📊", layout="wide")

st.markdown(
    """
    <style>
      .block-container { padding-top: 2rem; padding-bottom: 2rem; }
      [data-testid="stMetric"] {
        background: #ffffff; border: 1px solid #e7e7e7; border-radius: 10px; padding: 14px 18px;
      }
      [data-testid="stMetricLabel"] p { color: #666666; font-size: 0.9rem; }
      h3 { margin-top: 0.5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_default() -> pd.DataFrame:
    return load_sales(DEFAULT_DATA_PATH)


@st.cache_data(show_spinner=False)
def load_uploaded(content: bytes) -> pd.DataFrame:
    import io

    return load_sales(io.BytesIO(content))


# ---------------------------------------------------------------- Data source
with st.sidebar:
    st.header("Data")
    uploaded = st.file_uploader(
        "Upload your own sales CSV",
        type="csv",
        help="Required columns: " + ", ".join(REQUIRED_COLUMNS) + ". Optional: order_id, customer_id, unit_price, discount.",
    )

if uploaded is not None:
    try:
        df = load_uploaded(uploaded.getvalue())
        source_label = f"Uploaded file: {uploaded.name}"
    except DataValidationError as exc:
        st.sidebar.error(str(exc))
        df = load_default()
        source_label = "Sample dataset (upload failed)"
else:
    df = load_default()
    source_label = "Sample dataset (synthetic data)"

min_date, max_date = df["order_date"].min().date(), df["order_date"].max().date()

# ---------------------------------------------------------------- Filters
with st.sidebar:
    st.caption(source_label)
    st.header("Filters")
    default_start = max(min_date, (pd.Timestamp(max_date) - pd.DateOffset(years=1) + pd.Timedelta(days=1)).date())
    date_range = st.date_input("Date range", value=(default_start, max_date), min_value=min_date, max_value=max_date)
    regions = st.multiselect("Region", sorted(df["region"].unique()), placeholder="All regions")
    channels = st.multiselect("Channel", sorted(df["channel"].unique()), placeholder="All channels")
    categories = st.multiselect("Category", sorted(df["category"].unique()), placeholder="All categories")

if not isinstance(date_range, tuple) or len(date_range) != 2:
    st.info("Select an end date to update the dashboard.")
    st.stop()

filters = Filters(start=date_range[0], end=date_range[1], regions=regions, channels=channels, categories=categories)
current = apply_filters(df, filters)
prev_start, prev_end = previous_period(filters.start, filters.end)
previous = apply_filters(df, Filters(prev_start, prev_end, regions, channels, categories))

# ---------------------------------------------------------------- Header
st.title("Sales Analytics Dashboard")
st.caption(
    f"{filters.start:%d %b %Y} – {filters.end:%d %b %Y} · compared with {prev_start:%d %b %Y} – {prev_end:%d %b %Y}"
)

if current.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

# ---------------------------------------------------------------- KPIs
kpi, kpi_prev = compute_kpis(current), compute_kpis(previous)
has_previous = not previous.empty


def delta(cur: float, prev: float) -> str | None:
    change = pct_change(cur, prev) if has_previous else None
    return None if change is None else f"{change:+.1%} vs previous period"


cols = st.columns(4)
cols[0].metric("Revenue", money(kpi.revenue), delta(kpi.revenue, kpi_prev.revenue))
cols[1].metric("Orders", f"{kpi.orders:,}", delta(kpi.orders, kpi_prev.orders))
cols[2].metric("Average order value", money(kpi.avg_order_value, 2), delta(kpi.avg_order_value, kpi_prev.avg_order_value))
cols[3].metric("Units sold", f"{kpi.units:,}", delta(kpi.units, kpi_prev.units))

# ---------------------------------------------------------------- Trends
freq, period_label = choose_frequency(filters.start, filters.end)
left, right = st.columns([3, 2])
with left:
    st.subheader(f"Revenue by {period_label}")
    st.plotly_chart(charts.revenue_trend(revenue_over_time(current, freq), period_label), width="stretch")
with right:
    st.subheader("Online vs store")
    st.plotly_chart(
        charts.channel_trend(revenue_over_time(current, freq, by="channel"), sorted(df["channel"].unique())),
        width="stretch",
    )

# ---------------------------------------------------------------- Breakdown
left, right = st.columns(2)
with left:
    st.subheader("Revenue by category")
    st.plotly_chart(charts.revenue_bar(revenue_by(current, "category"), "category"), width="stretch")
with right:
    st.subheader("Revenue by region")
    st.plotly_chart(charts.revenue_bar(revenue_by(current, "region"), "region"), width="stretch")

# ---------------------------------------------------------------- Tables
st.subheader("Top 10 products")
st.dataframe(
    top_products(current, 10),
    width="stretch",
    column_config={
        "product": "Product",
        "category": "Category",
        "revenue": st.column_config.NumberColumn("Revenue", format=f"{charts.CURRENCY}%,.0f"),
        "units": st.column_config.NumberColumn("Units", format="%,d"),
        "orders": st.column_config.NumberColumn("Orders", format="%,d"),
    },
)

with st.expander(f"Filtered orders ({len(current):,} rows)"):
    st.dataframe(current, width="stretch", hide_index=True)
    st.download_button(
        "Download filtered data as CSV",
        current.to_csv(index=False).encode("utf-8"),
        file_name=f"sales_{filters.start}_{filters.end}.csv",
        mime="text/csv",
    )
