"""
test_silver.py

Checks that the cleaned (silver) data can be trusted. Run with:  pytest
"""

from tests.conftest import scalar


def test_no_repeated_records(con):
    # The same record from the same dataset on the same day must appear only
    # once, or we'd count its spend and revenue twice.
    repeats = scalar(con, """
        SELECT COUNT(*) FROM (
            SELECT source_name, source_record_id, activity_date
            FROM silver_marketing
            GROUP BY ALL HAVING COUNT(*) > 1
        )
    """)
    assert repeats == 0


def test_no_negative_money(con):
    # Spend and revenue can be zero, never negative.
    assert scalar(con, "SELECT COUNT(*) FROM silver_marketing WHERE spend_usd < 0 OR revenue_usd < 0") == 0


def test_funnel_makes_sense(con):
    # You can't convert more people than clicked, or click more than saw the ad.
    bad = scalar(con, "SELECT COUNT(*) FROM silver_marketing WHERE conversions > clicks OR clicks > impressions")
    assert bad == 0


def test_every_row_has_a_channel_and_market(con):
    # The lookups must have matched every row; anything else belongs in quarantine.
    unmatched = scalar(con, "SELECT COUNT(*) FROM silver_marketing WHERE channel_name IS NULL OR country_code IS NULL")
    assert unmatched == 0


def test_every_row_is_accounted_for(con):
    # rows received = set aside + repeats removed + kept, for every source.
    assert scalar(con, "SELECT COUNT(*) FROM quality_report WHERE NOT all_rows_accounted_for") == 0


def test_both_datasets_made_it_through(con):
    # We stack two datasets; both must be present, together 100k+ rows.
    sources = scalar(con, "SELECT COUNT(DISTINCT source_name) FROM silver_marketing")
    rows = scalar(con, "SELECT COUNT(*) FROM silver_marketing")
    assert sources == 2
    assert rows >= 100_000
