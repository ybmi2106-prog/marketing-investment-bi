-- silver_marketing.sql
--
-- Business purpose: put two very different marketing datasets into one
-- common shape, so a revenue team can compare every channel and market
-- using the same definitions of "spend", "conversion" and "revenue".
--
-- Input:   bronze_mena_digital_ads, bronze_us_campaigns, lookup_channel, lookup_market
-- Output:  silver_marketing      (clean rows, ready for reporting)
--          quarantine_marketing  (rows we set aside, each with a reason)
--          silver_marketing_duplicates_removed (how many repeats we dropped)


-- ---------------------------------------------------------------------------
-- Rule 1: Line both datasets up in one shape.
-- ---------------------------------------------------------------------------
-- Each dataset names its columns differently. Here we translate both into
-- the same business vocabulary and stack them. source_name stays on every
-- row so we always know which dataset a number came from.
--
-- How each business field is filled:
--   spend_usd     MENA: "spend".  US: "Acquisition_Cost", which arrives as
--                 text like "$16,174.00", so we strip the $ and commas.
--   conversions   MENA: "conversions".  US: the dataset only gives a
--                 conversion rate, so conversions = clicks x conversion rate.
--   revenue_usd   MENA: "revenue" (only Sales and Leads campaigns earn revenue;
--                 awareness campaigns show 0).  US: the dataset only gives ROI,
--                 so revenue = spend x (1 + ROI), since ROI = (revenue - spend) / spend.
--
-- TRY_CAST turns text into numbers and gives NULL (not an error) when a value
-- can't be read. Rule 3 then catches those NULLs.
CREATE OR REPLACE TABLE stg_marketing AS
SELECT
    'mena_digital_ads'                                    AS source_name,
    ad_id                                                 AS source_record_id,
    campaign_name,
    objective                                             AS campaign_objective,
    TRY_STRPTIME(date, '%d/%m/%Y')::DATE                  AS activity_date,
    TRIM(country)                                         AS source_market_name,
    TRIM(platform)                                        AS source_channel_name,
    TRY_CAST(spend AS DOUBLE)                             AS spend_usd,
    TRY_CAST(impressions AS BIGINT)                       AS impressions,
    TRY_CAST(clicks AS BIGINT)                            AS clicks,
    TRY_CAST(conversions AS BIGINT)                       AS conversions,
    TRY_CAST(revenue AS DOUBLE)                           AS revenue_usd
FROM bronze_mena_digital_ads

UNION ALL

SELECT
    'us_campaigns'                                        AS source_name,
    Campaign_ID                                           AS source_record_id,
    Company || ' - ' || Campaign_Type                     AS campaign_name,
    Campaign_Type                                         AS campaign_objective,
    TRY_STRPTIME(Date, '%Y-%m-%d')::DATE                  AS activity_date,
    TRIM(Location)                                        AS source_market_name,
    TRIM(Channel_Used)                                    AS source_channel_name,
    TRY_CAST(REPLACE(REPLACE(Acquisition_Cost, '$', ''), ',', '') AS DOUBLE)
                                                          AS spend_usd,
    TRY_CAST(Impressions AS BIGINT)                       AS impressions,
    TRY_CAST(Clicks AS BIGINT)                            AS clicks,
    CAST(ROUND(TRY_CAST(Clicks AS DOUBLE) * TRY_CAST(Conversion_Rate AS DOUBLE)) AS BIGINT)
                                                          AS conversions,
    TRY_CAST(REPLACE(REPLACE(Acquisition_Cost, '$', ''), ',', '') AS DOUBLE)
        * (1 + TRY_CAST(ROI AS DOUBLE))                   AS revenue_usd
FROM bronze_us_campaigns;


-- ---------------------------------------------------------------------------
-- Rule 2: Give every row a business channel and a market.
-- ---------------------------------------------------------------------------
-- The lookups turn labels like "Facebook", "Instagram" and "Meta" into one
-- channel ("Meta (Facebook & Instagram)"), and "KSA" or "Chicago" into a
-- country, sales region and market tier. A LEFT JOIN keeps rows that don't
-- match, so Rule 3 can quarantine them instead of losing them silently.
CREATE OR REPLACE TABLE stg_marketing_labelled AS
SELECT
    s.*,
    c.channel_name,
    c.channel_group,
    c.is_paid = 'true'        AS is_paid_channel,
    m.country_code,
    m.country_name,
    m.sales_region,
    m.market_tier,
    -- For US rows the market label is a city; for MENA rows it's the country.
    CASE WHEN m.country_code = 'USA' THEN s.source_market_name END AS city
FROM stg_marketing s
LEFT JOIN lookup_channel c ON s.source_channel_name = c.source_channel_name
LEFT JOIN lookup_market  m ON s.source_market_name  = m.source_market_name;


-- ---------------------------------------------------------------------------
-- Rule 3: Set aside rows a revenue team couldn't trust, with a reason.
-- ---------------------------------------------------------------------------
-- We check in order and record the first problem we find. Nothing is
-- deleted: every set-aside row is kept in quarantine_marketing.
CREATE OR REPLACE TABLE stg_marketing_checked AS
SELECT
    *,
    CASE
        WHEN activity_date IS NULL                         THEN 'Date missing or unreadable'
        WHEN spend_usd IS NULL                             THEN 'Spend missing or unreadable'
        WHEN spend_usd < 0                                 THEN 'Negative spend'
        WHEN impressions IS NULL OR clicks IS NULL
          OR conversions IS NULL OR revenue_usd IS NULL    THEN 'Performance numbers missing'
        WHEN clicks > impressions                          THEN 'More clicks than people who saw the ad'
        WHEN conversions > clicks                          THEN 'More conversions than clicks'
        WHEN revenue_usd < 0                               THEN 'Negative revenue'
        WHEN channel_name IS NULL                          THEN 'Channel not in our channel list'
        WHEN country_code IS NULL                          THEN 'Market not in our market list'
    END AS quarantine_reason
FROM stg_marketing_labelled;

CREATE OR REPLACE TABLE quarantine_marketing AS
SELECT * FROM stg_marketing_checked
WHERE quarantine_reason IS NOT NULL;


-- ---------------------------------------------------------------------------
-- Rule 4: Remove repeats, so no spend or revenue is counted twice.
-- ---------------------------------------------------------------------------
-- A repeat is the same record from the same dataset on the same day. We keep
-- the first copy and count how many we dropped, so the quality report can
-- prove every row is accounted for.
CREATE OR REPLACE TABLE stg_marketing_ranked AS
SELECT
    *,
    ROW_NUMBER() OVER (
        PARTITION BY source_name, source_record_id, activity_date
        ORDER BY source_record_id
    ) AS copy_number
FROM stg_marketing_checked
WHERE quarantine_reason IS NULL;

CREATE OR REPLACE TABLE silver_marketing_duplicates_removed AS
SELECT source_name, COUNT(*) AS duplicates_removed
FROM stg_marketing_ranked
WHERE copy_number > 1
GROUP BY source_name;


-- ---------------------------------------------------------------------------
-- Rule 5: What's left is our clean, trusted marketing table.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE silver_marketing AS
SELECT
    source_name,
    source_record_id,
    activity_date,
    campaign_name,
    campaign_objective,
    channel_name,
    channel_group,
    is_paid_channel,
    country_code,
    country_name,
    city,
    sales_region,
    market_tier,
    spend_usd,
    impressions,
    clicks,
    conversions,
    revenue_usd
FROM stg_marketing_ranked
WHERE copy_number = 1;

-- Tidy up the working tables; only the results above are kept.
DROP TABLE stg_marketing;
DROP TABLE stg_marketing_labelled;
DROP TABLE stg_marketing_ranked;
