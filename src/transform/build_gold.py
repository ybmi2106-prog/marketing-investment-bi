"""
build_gold.py

Builds the gold layer: the star schema that Tableau reads, and the KPI
tables a revenue team looks at. Like silver, the logic lives in SQL
(sql/gold/gold.sql and sql/gold/kpis.sql) and this script just runs it.

Star schema in plain words:
    fact tables hold the numbers (spend, conversions, revenue, GDP growth)
    dimension tables describe them (which channel, which country, which day)
    the two fact tables never join each other directly; they meet through
    the shared dimensions dim_country and dim_date

Output tables in DuckDB:
    dim_date, dim_channel, dim_country, dim_data_source
    fact_marketing_daily, fact_economy
    kpi_channel_scorecard, kpi_channel_scorecard_revenue_campaigns, kpi_market_scorecard, kpi_channel_by_economic_climate,
    kpi_channel_by_market_tier, kpi_monthly_trend
"""

from src.utils.duckdb_helpers import connect, count, run_sql_file
from src.utils.logger import get_logger

log = get_logger(__name__)

GOLD_TABLES = [
    "dim_date", "dim_channel", "dim_country", "dim_data_source",
    "fact_marketing_daily", "fact_economy",
    "kpi_channel_scorecard", "kpi_channel_scorecard_revenue_campaigns", "kpi_market_scorecard", "kpi_channel_by_economic_climate",
    "kpi_channel_by_market_tier", "kpi_monthly_trend",
]


def main():
    # Step 1: Connect to the same DuckDB file silver used.
    con = connect()

    # Step 2: Build the dimensions and facts, then the KPI tables on top.
    run_sql_file(con, "gold/gold.sql")
    run_sql_file(con, "gold/kpis.sql")

    # Step 3: Log every gold table's size, so the run reads like a summary.
    for table in GOLD_TABLES:
        log.info(f"{table}: {count(con, table):,} rows")
    con.close()


if __name__ == "__main__":
    main()
