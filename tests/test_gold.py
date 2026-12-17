"""
test_gold.py

Checks that the star schema hangs together. Run with:  pytest
"""

from tests.conftest import scalar


def test_fact_grain_is_unique(con):
    # One row per day, channel, market, objective and dataset. A repeat would double-count.
    repeats = scalar(con, """
        SELECT COUNT(*) FROM (
            SELECT date_key, channel_key, country_code, market_name, source_name, campaign_objective
            FROM fact_marketing_daily GROUP BY ALL HAVING COUNT(*) > 1
        )
    """)
    assert repeats == 0


def test_every_fact_row_links_to_its_dimensions(con):
    # No orphan rows: every date, channel and country in the fact exists in its dimension.
    orphans = scalar(con, """
        SELECT COUNT(*) FROM fact_marketing_daily f
        LEFT JOIN dim_date d    USING (date_key)
        LEFT JOIN dim_channel c USING (channel_key)
        LEFT JOIN dim_country k USING (country_code)
        WHERE d.date_key IS NULL OR c.channel_key IS NULL OR k.country_code IS NULL
    """)
    assert orphans == 0


def test_dim_date_has_no_gaps(con):
    # One row per day from first to last, with no holes.
    days_expected = scalar(con, "SELECT DATEDIFF('day', MIN(full_date), MAX(full_date)) + 1 FROM dim_date")
    assert scalar(con, "SELECT COUNT(*) FROM dim_date") == days_expected


def test_economy_has_one_row_per_country_year(con):
    repeats = scalar(con, "SELECT COUNT(*) FROM (SELECT country_code, year FROM fact_economy GROUP BY ALL HAVING COUNT(*) > 1)")
    assert repeats == 0
