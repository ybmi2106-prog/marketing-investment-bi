"""
app.py  (Streamlit dashboard)

The interactive version of our dashboard, built straight from the gold
tables in data/gold/. Three pages, each answering one business question:

    1. Overview          What happened?   Headline KPIs, channel returns, monthly trend
    2. Drivers           Why?             Budget vs return, revenue campaigns, economy, markets
    3. Data quality      Can we trust it? Row reconciliation, set-aside rows, checks

Every page title states the finding for whatever you've filtered, and the
KPIs are recalculated as total divided by total each time you change a filter.

Run it with:
    python run_pipeline.py            (once, to build data/gold/)
    streamlit run dashboard/app.py
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = PROJECT_ROOT / "data" / "gold"

# One fixed colour per channel, so a channel looks the same on every chart and page.
CHANNEL_COLOURS = {
    "Google Search": "#2E7D32",
    "Meta (Facebook & Instagram)": "#1565C0",
    "TikTok": "#212121",
    "Snapchat": "#F9A825",
    "LinkedIn": "#0277BD",
    "Google Display": "#8E24AA",
    "YouTube": "#C62828",
    "Email": "#6D4C41",
    "Website": "#546E7A",
}
CLIMATE_ORDER = ["Contracting", "Slow growth", "Strong growth", "No economic data"]

st.set_page_config(page_title="Where should the next marketing dollar go?", page_icon="💰", layout="wide")


# ---------------------------------------------------------------------------
# Step 1: Load the gold tables and join them into one flat table to filter on.
# ---------------------------------------------------------------------------
@st.cache_data
def load_data():
    """Read the star schema and join facts to their dimensions once."""
    if not (GOLD_DIR / "fact_marketing_daily.parquet").exists():
        return None

    def read(name):
        return pd.read_parquet(GOLD_DIR / f"{name}.parquet")

    fact = read("fact_marketing_daily")
    dates = read("dim_date")
    channels = read("dim_channel")
    countries = read("dim_country")
    sources = read("dim_data_source")
    economy = read("fact_economy")

    df = (
        fact.merge(dates[["date_key", "full_date", "year", "year_month"]], on="date_key")
        .merge(channels, on="channel_key")
        .merge(countries, on="country_code")
        .merge(sources[["source_name", "data_source_label"]], on="source_name")
        .merge(
            economy[["country_code", "year", "economic_climate", "gdp_growth_pct"]],
            on=["country_code", "year"],
            how="left",
        )
    )
    df["economic_climate"] = df["economic_climate"].fillna("No economic data")
    return {
        "marketing": df,
        "quality": read("quality_report"),
        "reasons": read("quality_quarantine_reasons"),
    }


def kpis(frame, by=None):
    """Totals and ratios. Always total divided by total, never an average of ratios."""
    grouped = frame.groupby(by) if by else frame.assign(_all=1).groupby("_all")
    out = grouped[["spend_usd", "revenue_usd", "conversions", "clicks"]].sum()
    out["revenue_per_dollar"] = out["revenue_usd"] / out["spend_usd"].replace(0, pd.NA)
    out["cost_per_conversion"] = out["spend_usd"] / out["conversions"].replace(0, pd.NA)
    out["conversion_rate_pct"] = 100 * out["conversions"] / out["clicks"].replace(0, pd.NA)
    out["share_of_budget_pct"] = 100 * out["spend_usd"] / out["spend_usd"].sum()
    return out.reset_index()


def money(x):
    if pd.isna(x):
        return "n/a"
    if abs(x) >= 1e9:
        return f"${x / 1e9:.2f}B"
    if abs(x) >= 1e6:
        return f"${x / 1e6:.1f}M"
    if abs(x) >= 1e3:
        return f"${x / 1e3:.0f}K"
    return f"${x:,.2f}"


data = load_data()
if data is None:
    st.error("No gold data yet. Run `python run_pipeline.py` from the project folder first.")
    st.stop()

marketing = data["marketing"]


# ---------------------------------------------------------------------------
# Step 2: Filters in the sidebar. They apply to every page.
# ---------------------------------------------------------------------------
st.sidebar.title("💰 Marketing investment")
page = st.sidebar.radio("Page", ["1 · Overview", "2 · Drivers", "3 · Data quality"])

st.sidebar.markdown("### Filters")
# The two datasets run at very different budgets, so we look at one at a time.
source = st.sidebar.selectbox(
    "Data source",
    sorted(marketing["data_source_label"].unique()),
    help="The two datasets run at very different budgets, so we never mix them in one number.",
)
in_source = marketing[marketing["data_source_label"] == source]

regions = st.sidebar.multiselect("Sales region", sorted(in_source["sales_region"].unique()))
tiers = st.sidebar.multiselect("Market tier", sorted(in_source["market_tier"].unique()))
channel_pick = st.sidebar.multiselect("Channel", sorted(in_source["channel_name"].unique()))
years = sorted(in_source["year"].unique())
year_range = (
    st.sidebar.select_slider("Years", options=years, value=(years[0], years[-1])) if len(years) > 1 else (years[0], years[0])
)

df = in_source[in_source["year"].between(*year_range)]
if regions:
    df = df[df["sales_region"].isin(regions)]
if tiers:
    df = df[df["market_tier"].isin(tiers)]
if channel_pick:
    df = df[df["channel_name"].isin(channel_pick)]

st.sidebar.caption(
    f"{source} · {df['full_date'].min():%d %b %Y} to {df['full_date'].max():%d %b %Y}\n\n"
    "Sources: Kaggle marketing datasets (synthetic), World Bank API, our own lookups."
)

if df.empty:
    st.warning("No data for this combination of filters.")
    st.stop()


# ---------------------------------------------------------------------------
# Page 1: Overview. What happened?
# ---------------------------------------------------------------------------
if page.startswith("1"):
    by_channel = kpis(df, "channel_name").sort_values("revenue_per_dollar", ascending=False)
    total = kpis(df).iloc[0]
    best = by_channel.iloc[0]
    losing = by_channel[by_channel["revenue_per_dollar"] < 1]

    # The title states the finding for the current filters.
    if len(losing) and len(losing) == len(by_channel) - 1:
        title = f"{best['channel_name']} returns ${best['revenue_per_dollar']:.2f} per $1. Every other channel loses money."
    elif len(losing):
        title = f"{best['channel_name']} leads at ${best['revenue_per_dollar']:.2f} per $1. {len(losing)} of {len(by_channel)} channels lose money."
    else:
        title = f"Every channel pays back. {best['channel_name']} leads at ${best['revenue_per_dollar']:.2f} per $1."
    st.title(title)
    st.caption("Overview · What happened?")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total spend", money(total["spend_usd"]))
    c2.metric("Total revenue", money(total["revenue_usd"]))
    c3.metric("Revenue per $1 spent", f"${total['revenue_per_dollar']:.2f}")
    c4.metric("Cost per conversion", money(total["cost_per_conversion"]))
    c5.metric("Click-to-conversion rate", f"{total['conversion_rate_pct']:.2f}%")

    left, right = st.columns([1, 1])
    with left:
        fig = px.bar(
            by_channel.sort_values("revenue_per_dollar"),
            x="revenue_per_dollar", y="channel_name", orientation="h",
            color="channel_name", color_discrete_map=CHANNEL_COLOURS,
            labels={"revenue_per_dollar": "Revenue per $1 spent", "channel_name": ""},
            title="Revenue back for every $1 spent, by channel",
            text=by_channel.sort_values("revenue_per_dollar")["revenue_per_dollar"].map(lambda v: f"${v:.2f}"),
        )
        fig.add_vline(x=1, line_dash="dash", line_color="grey", annotation_text="Break-even")
        fig.update_layout(showlegend=False, height=420)
        st.plotly_chart(fig, width="stretch")

    with right:
        monthly = kpis(df, "year_month").sort_values("year_month")
        fig = go.Figure()
        fig.add_bar(x=monthly["year_month"], y=monthly["spend_usd"], name="Spend", marker_color="#B0BEC5")
        fig.add_scatter(x=monthly["year_month"], y=monthly["revenue_usd"], name="Revenue", mode="lines+markers", line_color="#2E7D32")
        fig.update_layout(title="Monthly spend vs revenue", height=420, yaxis_title="USD", legend_orientation="h")
        st.plotly_chart(fig, width="stretch")

    st.markdown("#### Channel scorecard")
    st.dataframe(
        by_channel.rename(columns={
            "channel_name": "Channel", "spend_usd": "Spend ($)", "revenue_usd": "Revenue ($)",
            "conversions": "Conversions", "revenue_per_dollar": "Revenue per $1",
            "cost_per_conversion": "Cost per conversion ($)", "conversion_rate_pct": "Conversion rate (%)",
            "share_of_budget_pct": "Share of budget (%)",
        }).drop(columns="clicks"),
        hide_index=True, width="stretch",
        column_config={
            "Spend ($)": st.column_config.NumberColumn(format="$%.0f"),
            "Revenue ($)": st.column_config.NumberColumn(format="$%.0f"),
            "Revenue per $1": st.column_config.NumberColumn(format="$%.2f"),
            "Cost per conversion ($)": st.column_config.NumberColumn(format="$%.2f"),
            "Conversion rate (%)": st.column_config.NumberColumn(format="%.2f%%"),
            "Share of budget (%)": st.column_config.NumberColumn(format="%.1f%%"),
        },
    )


# ---------------------------------------------------------------------------
# Page 2: Drivers. Why did it happen?
# ---------------------------------------------------------------------------
elif page.startswith("2"):
    by_channel = kpis(df, "channel_name")
    worst = by_channel.sort_values("revenue_per_dollar").iloc[0]
    best = by_channel.sort_values("revenue_per_dollar").iloc[-1]
    ratio = worst["cost_per_conversion"] / best["cost_per_conversion"] if best["cost_per_conversion"] else float("nan")
    st.title(
        f"{worst['channel_name']} takes {worst['share_of_budget_pct']:.0f}% of budget "
        f"at {ratio:.0f}x the cost per conversion of {best['channel_name']}."
        if ratio > 1.5 else "No channel stands out: every channel costs about the same per conversion."
    )
    st.caption("Drivers · Why did it happen?")

    left, right = st.columns(2)
    with left:
        fig = px.scatter(
            by_channel, x="share_of_budget_pct", y="revenue_per_dollar", size="spend_usd",
            color="channel_name", color_discrete_map=CHANNEL_COLOURS, text="channel_name",
            labels={"share_of_budget_pct": "Share of budget (%)", "revenue_per_dollar": "Revenue per $1 spent"},
            title="Where the money goes vs what it brings back",
        )
        fig.add_hline(y=1, line_dash="dash", line_color="grey", annotation_text="Break-even")
        fig.update_traces(textposition="top center")
        fig.update_layout(showlegend=False, height=430)
        st.plotly_chart(fig, width="stretch")

    with right:
        # Revenue campaigns only: in the MENA data awareness campaigns never record
        # revenue, so this is the like-for-like comparison.
        revenue_only = kpis(df[df["is_revenue_campaign"]], "channel_name").sort_values("revenue_per_dollar")
        fig = px.bar(
            revenue_only, x="revenue_per_dollar", y="channel_name", orientation="h",
            color="channel_name", color_discrete_map=CHANNEL_COLOURS,
            labels={"revenue_per_dollar": "Revenue per $1 spent", "channel_name": ""},
            title="Sales & lead campaigns only (like for like)",
            text=revenue_only["revenue_per_dollar"].map(lambda v: f"${v:.2f}"),
        )
        fig.add_vline(x=1, line_dash="dash", line_color="grey")
        fig.update_layout(showlegend=False, height=430)
        st.plotly_chart(fig, width="stretch")

    left, right = st.columns(2)
    with left:
        climate = kpis(df, ["economic_climate", "channel_name"])
        fig = px.bar(
            climate, x="economic_climate", y="revenue_per_dollar", color="channel_name", barmode="group",
            color_discrete_map=CHANNEL_COLOURS,
            category_orders={"economic_climate": CLIMATE_ORDER},
            labels={"economic_climate": "Economic climate (World Bank GDP growth)", "revenue_per_dollar": "Revenue per $1", "channel_name": "Channel"},
            title="Do channels hold up when the economy slows?",
        )
        fig.add_hline(y=1, line_dash="dash", line_color="grey")
        fig.update_layout(height=430, legend_orientation="h", legend_y=-0.3)
        st.plotly_chart(fig, width="stretch")

    with right:
        market_col = "market_name" if df["country_code"].nunique() == 1 else "country_name"
        markets = kpis(df, market_col).sort_values("revenue_per_dollar")
        markets["result"] = markets["revenue_per_dollar"].map(lambda v: "Makes money" if v >= 1 else "Loses money")
        fig = px.bar(
            markets, x="revenue_per_dollar", y=market_col, orientation="h", color="result",
            color_discrete_map={"Makes money": "#2E7D32", "Loses money": "#C62828"},
            labels={"revenue_per_dollar": "Revenue per $1 spent", market_col: ""},
            title="Which markets pay back?",
            text=markets["revenue_per_dollar"].map(lambda v: f"${v:.2f}"),
        )
        fig.add_vline(x=1, line_dash="dash", line_color="grey")
        fig.update_layout(height=430, legend_title="")
        st.plotly_chart(fig, width="stretch")

    st.markdown("#### Revenue per $1 by market tier and channel")
    tier = kpis(df, ["market_tier", "channel_name"]).pivot(index="channel_name", columns="market_tier", values="revenue_per_dollar")
    fig = px.imshow(tier, text_auto=".2f", color_continuous_scale="RdYlGn", color_continuous_midpoint=1, aspect="auto",
                    labels={"color": "Revenue per $1", "x": "Market tier", "y": ""})
    fig.update_layout(height=380)
    st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------------------
# Page 3: Data quality. Can we trust the numbers?
# ---------------------------------------------------------------------------
else:
    quality = data["quality"]
    total_in = int(quality["rows_received"].sum())
    all_ok = bool(quality["all_rows_accounted_for"].all())
    marketing_rows = int(quality.loc[quality["source_name"] != "worldbank", "rows_received"].sum())
    st.title(
        f"All {marketing_rows:,} marketing rows accounted for."
        if all_ok else "Warning: some rows don't reconcile. Check the table below."
    )
    st.caption("Data quality · Can we trust the numbers?")

    c1, c2, c3 = st.columns(3)
    c1.metric("Rows received", f"{total_in:,}")
    c2.metric("Rows set aside (quarantined)", f"{int(quality['rows_set_aside'].sum()):,}")
    c3.metric("Repeats removed", f"{int(quality['repeats_removed'].sum()):,}")

    st.markdown("#### Every row is received, set aside, removed or kept")
    st.dataframe(
        quality.rename(columns={
            "source_name": "Source", "rows_received": "Received", "rows_set_aside": "Set aside",
            "repeats_removed": "Repeats removed", "rows_kept": "Kept", "all_rows_accounted_for": "All accounted for?",
        }),
        hide_index=True, width="stretch",
    )

    st.markdown("#### Why rows were set aside")
    if len(data["reasons"]):
        st.dataframe(
            data["reasons"].rename(columns={"source_name": "Source", "quarantine_reason": "Reason", "rows_set_aside": "Rows"}),
            hide_index=True, width="stretch",
        )
    else:
        st.info("No rows were set aside.")

    st.markdown("#### The checks we run on every pipeline run")
    st.markdown(
        """
- No record counted twice, in clean data or in the reporting tables
- No negative spend or revenue
- The funnel makes sense: impressions ≥ clicks ≥ conversions
- Every row matched a known channel and market
- Every reporting row links to a date, channel and country
- Every row received is set aside, removed or kept
- Cost per conversion is total ÷ total (checked against a hand calculation)
- Total spend in the reporting tables matches the clean data to the cent
- Channel budget shares add up to 100%
"""
    )
    if st.button("Run the checks now"):
        with st.spinner("Running pytest..."):
            result = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "tests"], cwd=PROJECT_ROOT, capture_output=True, text=True
            )
        (st.success if result.returncode == 0 else st.error)(result.stdout.strip().splitlines()[-1])

    st.caption(
        "Sources: MENA digital ads and US campaigns (Kaggle, synthetic), World Bank Indicators API, "
        "our channel and market lookup tables. Both marketing datasets are synthetic, so findings describe these datasets."
    )
