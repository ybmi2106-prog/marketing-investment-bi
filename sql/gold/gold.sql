-- gold.sql
--
-- Business purpose: the reporting model a revenue team (and Tableau) reads.
-- It's a star schema: fact tables hold the numbers we measure, dimension
-- tables describe them (which channel, which country, which day).
--
-- Grain (what one row means) of each fact table:
--   fact_marketing_daily : one channel, in one market, on one day, for one
--                          campaign objective, from one dataset
--                          (market = a country for MENA, a city for the US)
--   fact_economy         : one country in one year
--
-- The two facts never join each other directly. They meet through the
-- shared dimensions: dim_country (by country) and dim_date (by year).


-- ---------------------------------------------------------------------------
-- dim_date: one row per calendar day our marketing data covers.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_date AS
WITH days AS (
    SELECT UNNEST(GENERATE_SERIES(
        (SELECT MIN(activity_date) FROM silver_marketing),
        (SELECT MAX(activity_date) FROM silver_marketing),
        INTERVAL 1 DAY
    ))::DATE AS full_date
)
SELECT
    CAST(STRFTIME(full_date, '%Y%m%d') AS INTEGER)         AS date_key,
    full_date,
    YEAR(full_date)                                        AS year,
    QUARTER(full_date)                                     AS quarter,
    YEAR(full_date) || '-Q' || QUARTER(full_date)          AS year_quarter,
    MONTH(full_date)                                       AS month,
    STRFTIME(full_date, '%b')                              AS month_name,
    STRFTIME(full_date, '%Y-%m')                           AS year_month,
    STRFTIME(full_date, '%a')                              AS day_name,
    DAYOFWEEK(full_date) IN (0, 6)                         AS is_weekend
FROM days;


-- ---------------------------------------------------------------------------
-- dim_channel: one row per business channel (after merging labels like
-- Facebook / Instagram / Meta into one).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_channel AS
SELECT
    ROW_NUMBER() OVER (ORDER BY channel_group, channel_name) AS channel_key,
    channel_name,
    channel_group,
    is_paid_channel
FROM (SELECT DISTINCT channel_name, channel_group, is_paid_channel FROM silver_marketing);


-- ---------------------------------------------------------------------------
-- dim_country: one row per country. Shared by both fact tables, which is
-- what lets us put marketing results next to the economy.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_country AS
SELECT DISTINCT
    country_code,
    country_name,
    sales_region,
    market_tier
FROM silver_marketing;


-- ---------------------------------------------------------------------------
-- dim_data_source: which dataset a row came from, in plain words.
-- The two datasets run at very different scales (US campaigns are much
-- bigger), so the dashboard should always let you pick one.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_data_source AS
SELECT * FROM (VALUES
    ('mena_digital_ads', 'MENA digital ads (2023-2025)', 'Daily ad results in 12 Middle East & North Africa markets'),
    ('us_campaigns',     'US campaigns (2021)',          'Campaign results in 5 US cities')
) AS t(source_name, data_source_label, data_source_description);


-- ---------------------------------------------------------------------------
-- fact_marketing_daily: the money and the funnel, at the grain above.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_marketing_daily AS
SELECT
    CAST(STRFTIME(s.activity_date, '%Y%m%d') AS INTEGER) AS date_key,
    c.channel_key,
    s.country_code,
    COALESCE(s.city, s.country_name)                     AS market_name,
    s.source_name,
    s.campaign_objective,
    -- In the MENA data only Sales and Leads campaigns are meant to earn
    -- revenue; awareness campaigns (Reach, Video Views...) always show $0.
    -- This flag lets us compare channels fairly on revenue campaigns only.
    s.source_name = 'us_campaigns'
        OR s.campaign_objective IN ('Sales', 'Leads')    AS is_revenue_campaign,
    COUNT(*)                                             AS campaigns_run,
    SUM(s.spend_usd)                                     AS spend_usd,
    SUM(s.impressions)                                   AS impressions,
    SUM(s.clicks)                                        AS clicks,
    SUM(s.conversions)                                   AS conversions,
    SUM(s.revenue_usd)                                   AS revenue_usd
FROM silver_marketing s
JOIN dim_channel c USING (channel_name)
GROUP BY ALL;


-- ---------------------------------------------------------------------------
-- fact_economy: how each country's economy did each year, plus a simple
-- label so a VP can slice results by "economic climate" without reading
-- GDP figures.
--   Contracting    GDP shrank
--   Slow growth    GDP grew less than 3%
--   Strong growth  GDP grew 3% or more
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_economy AS
SELECT
    w.country_code,
    w.year,
    w.gdp_growth_pct,
    w.inflation_pct,
    CASE
        WHEN w.gdp_growth_pct IS NULL THEN 'No data'
        WHEN w.gdp_growth_pct < 0     THEN 'Contracting'
        WHEN w.gdp_growth_pct < 3     THEN 'Slow growth'
        ELSE 'Strong growth'
    END AS economic_climate,
    CASE
        WHEN w.inflation_pct IS NULL THEN 'No data'
        WHEN w.inflation_pct >= 10   THEN 'High inflation (10%+)'
        WHEN w.inflation_pct >= 3    THEN 'Moderate inflation (3-10%)'
        ELSE 'Low inflation (under 3%)'
    END AS inflation_level
FROM silver_worldbank w
WHERE w.country_code IN (SELECT country_code FROM dim_country);
