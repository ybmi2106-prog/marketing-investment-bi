"""
quality_report.py

Answers the question every stakeholder should ask: "can I trust these
numbers?" It builds one small table that proves no row went missing:

    rows received  =  rows set aside (quarantined)  +  repeats removed  +  rows kept

If the two sides don't match for any source, something in the cleaning is
wrong and the pipeline stops. This table goes on the "Data quality" page
of the dashboard.

Output:  DuckDB tables quality_report and quality_quarantine_reasons,
         plus CSV copies in data/gold/
"""

from tabulate import tabulate

from config import settings
from src.utils.duckdb_helpers import connect
from src.utils.logger import get_logger

log = get_logger(__name__)

QUALITY_SQL = """
CREATE OR REPLACE TABLE quality_report AS
WITH received AS (
    SELECT 'mena_digital_ads' AS source_name, COUNT(*) AS rows_received FROM bronze_mena_digital_ads
    UNION ALL SELECT 'us_campaigns', COUNT(*) FROM bronze_us_campaigns
    UNION ALL SELECT 'worldbank', COUNT(*) FROM bronze_worldbank
),
set_aside AS (
    SELECT source_name, COUNT(*) AS rows_set_aside FROM quarantine_marketing GROUP BY source_name
    UNION ALL SELECT 'worldbank', COUNT(*) FROM quarantine_worldbank
),
repeats AS (
    SELECT source_name, duplicates_removed AS repeats_removed FROM silver_marketing_duplicates_removed
),
kept AS (
    SELECT source_name, COUNT(*) AS rows_kept FROM silver_marketing GROUP BY source_name
    -- World Bank silver is pivoted (one row per country-year, two indicators),
    -- so we count the indicator values kept, to compare like with like.
    UNION ALL
    SELECT 'worldbank',
           COUNT(gdp_growth_pct) + COUNT(inflation_pct)
    FROM silver_worldbank
)
SELECT
    r.source_name,
    r.rows_received,
    COALESCE(s.rows_set_aside, 0)   AS rows_set_aside,
    COALESCE(d.repeats_removed, 0)  AS repeats_removed,
    COALESCE(k.rows_kept, 0)        AS rows_kept,
    r.rows_received = COALESCE(s.rows_set_aside, 0) + COALESCE(d.repeats_removed, 0) + COALESCE(k.rows_kept, 0)
                                    AS all_rows_accounted_for
FROM received r
LEFT JOIN set_aside s USING (source_name)
LEFT JOIN repeats  d USING (source_name)
LEFT JOIN kept     k USING (source_name)
ORDER BY r.source_name;

CREATE OR REPLACE TABLE quality_quarantine_reasons AS
SELECT source_name, quarantine_reason, COUNT(*) AS rows_set_aside
FROM quarantine_marketing GROUP BY ALL
UNION ALL
SELECT 'worldbank', quarantine_reason, COUNT(*) FROM quarantine_worldbank GROUP BY ALL
ORDER BY rows_set_aside DESC;
"""


def main():
    con = connect()

    # Step 1: Count received, set aside, removed and kept for every source.
    con.execute(QUALITY_SQL)
    report = con.execute("SELECT * FROM quality_report").df()
    reasons = con.execute("SELECT * FROM quality_quarantine_reasons").df()

    # Step 2: Print both tables so the run log shows them.
    log.info("Row reconciliation:\n" + tabulate(report, headers="keys", tablefmt="github", showindex=False))
    if len(reasons):
        log.info("Why rows were set aside:\n" + tabulate(reasons, headers="keys", tablefmt="github", showindex=False))

    # Step 3: Save CSV copies for the dashboard.
    settings.GOLD_DIR.mkdir(parents=True, exist_ok=True)
    report.to_csv(settings.GOLD_DIR / "quality_report.csv", index=False)
    reasons.to_csv(settings.GOLD_DIR / "quality_quarantine_reasons.csv", index=False)
    con.close()

    # Step 4: Stop the pipeline if any source doesn't add up.
    broken = report[~report["all_rows_accounted_for"]]
    if len(broken):
        raise RuntimeError(f"Rows don't reconcile for: {broken['source_name'].tolist()}")
    log.info("Every row is accounted for in every source")


if __name__ == "__main__":
    main()
