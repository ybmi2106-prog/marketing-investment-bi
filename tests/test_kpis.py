"""
test_kpis.py

Checks the KPI numbers are sensible and calculated the right way. Run with:  pytest
"""

import pytest

from tests.conftest import scalar


def test_conversion_rate_between_0_and_100(con):
    bad = scalar(con, """
        SELECT COUNT(*) FROM kpi_channel_scorecard
        WHERE click_to_conversion_rate_pct < 0 OR click_to_conversion_rate_pct > 100
    """)
    assert bad == 0


def test_cost_per_conversion_is_total_over_total(con):
    # Recalculate Google Search's cost per conversion in the MENA data by hand
    # (total spend / total conversions) straight from silver, and check the
    # KPI table agrees. This proves we didn't average row-level percentages.
    by_hand = scalar(con, """
        SELECT SUM(spend_usd) / SUM(conversions) FROM silver_marketing
        WHERE source_name = 'mena_digital_ads' AND channel_name = 'Google Search'
    """)
    in_kpi = scalar(con, """
        SELECT cost_per_conversion_usd FROM kpi_channel_scorecard
        WHERE data_source LIKE 'MENA%' AND channel_name = 'Google Search'
    """)
    assert in_kpi == pytest.approx(by_hand, abs=0.01)


def test_total_spend_matches_silver(con):
    # Nothing lost or duplicated between silver and gold.
    silver = scalar(con, "SELECT SUM(spend_usd) FROM silver_marketing")
    gold = scalar(con, "SELECT SUM(spend_usd) FROM fact_marketing_daily")
    assert gold == pytest.approx(silver, rel=1e-9)


def test_budget_shares_add_up_to_100(con):
    # Within each dataset, channel budget shares should add to 100% (allowing for rounding).
    totals = con.execute("SELECT SUM(share_of_budget_pct) FROM kpi_channel_scorecard GROUP BY data_source").fetchall()
    for (total,) in totals:
        assert total == pytest.approx(100, abs=0.5)
