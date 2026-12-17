-- silver_worldbank.sql
--
-- Business purpose: one clean row per country per year saying how that
-- economy was doing (growth and inflation), so we can ask "do our channels
-- perform differently when the economy is strong or weak?"
--
-- Input:   bronze_worldbank (loaded from MongoDB or the raw JSON)
-- Output:  silver_worldbank, quarantine_worldbank


-- Rule 1: Fix the types and give the indicators business-friendly names.
CREATE OR REPLACE TABLE stg_worldbank AS
SELECT
    country_code,
    CASE indicator_code
        WHEN 'NY.GDP.MKTP.KD.ZG' THEN 'gdp_growth_pct'
        WHEN 'FP.CPI.TOTL.ZG'    THEN 'inflation_pct'
    END                                AS indicator_name,
    TRY_CAST(year AS INTEGER)          AS year,
    TRY_CAST(value AS DOUBLE)          AS value,
    -- Rule 2: Set aside rows we can't use, with a reason.
    CASE
        WHEN TRY_CAST(year AS INTEGER) IS NULL     THEN 'Year missing or unreadable'
        WHEN value IS NULL                         THEN 'No figure published for this year yet'
        WHEN country_code NOT IN (SELECT country_code FROM lookup_market)
                                                   THEN 'Country not in our market list'
    END                                AS quarantine_reason
FROM bronze_worldbank;

CREATE OR REPLACE TABLE quarantine_worldbank AS
SELECT * FROM stg_worldbank WHERE quarantine_reason IS NOT NULL;


-- Rule 3: One row per country and year, with each indicator as its own column.
-- MAX() just picks the single value; there is only one per country, indicator and year.
CREATE OR REPLACE TABLE silver_worldbank AS
SELECT
    country_code,
    year,
    MAX(CASE WHEN indicator_name = 'gdp_growth_pct' THEN value END) AS gdp_growth_pct,
    MAX(CASE WHEN indicator_name = 'inflation_pct'  THEN value END) AS inflation_pct
FROM stg_worldbank
WHERE quarantine_reason IS NULL
GROUP BY country_code, year;

DROP TABLE stg_worldbank;
