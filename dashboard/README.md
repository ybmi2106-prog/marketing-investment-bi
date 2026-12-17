# Dashboard plan

Two versions of the same dashboard:
- `app.py`: Streamlit. Run `streamlit run dashboard/app.py` from the project folder.
- `marketing_investment.twbx`: Tableau. All KPI tables are connected, with one empty sheet per chart below, named P1/P2/P3 by page. Rebuild it with `python dashboard/build_tableau_workbook.py`.

Three pages, each answering one business question. Page titles state the finding, not the topic. Connect Tableau to the CSV files in `data/gold/`.

## Page 1: Overview. What happened?
**Title:** "Google Search returns $3.78 per $1. Every other MENA channel loses money."
- KPI cards: total spend, total revenue, cost per conversion, revenue per dollar spent
- Bar chart: revenue per dollar spent by channel (`kpi_channel_scorecard`)
- Line chart: monthly spend vs revenue (`kpi_monthly_trend`)
- Filters: data source (default: MENA), market tier, sales region

## Page 2: Drivers. Why did it happen?
**Title:** "LinkedIn takes 20% of budget at 36x the cost per conversion of Search."
- Budget share vs revenue per dollar, by channel (`kpi_channel_scorecard`)
- Revenue campaigns only: like-for-like channel comparison (`kpi_channel_scorecard_revenue_campaigns`)
- Channel return by economic climate (`kpi_channel_by_economic_climate`): "Search holds up best when economies shrink"
- Market map or bar chart (`kpi_market_scorecard`): "Oman, Lebanon and Kuwait lead; Qatar, Bahrain and Egypt lose money"

## Page 3: Data quality
**Title:** "All 230,000 marketing rows accounted for. 14 of 14 checks pass."
- Row reconciliation table (`quality_report`)
- Rows set aside, by reason (`quality_quarantine_reasons`)
- List of test checks and results
- A line naming the data sources and date range

Files to add here:
- `marketing_investment.pdf` (export of all three pages)
- `screenshots/1_overview.png`, `2_drivers.png`, `3_quality.png`
