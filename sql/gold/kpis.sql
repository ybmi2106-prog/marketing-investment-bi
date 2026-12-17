-- kpis.sql
--
-- The numbers a VP of Revenue reads to decide where the next marketing
-- dollar goes. Every table is split by data source, because the two
-- datasets run at very different budgets and mixing them would let the
-- bigger one drown out the other.
--
-- How every KPI is calculated (always total divided by total, never an
-- average of percentages, so a $50 test doesn't count as much as a $50,000 campaign):
--
--   Cost per conversion       total spend / total conversions
--                             "what one new customer or lead costs us"
--   Revenue per dollar spent  total revenue / total spend
--                             "for every $1 in, how many come back"
--   Return on spend           (total revenue - total spend) / total spend
--                             "profit on marketing, as a percentage"
--   Click-to-conversion rate  total conversions / total clicks
--                             "how good the channel is at closing interest"
--   Share of budget           this channel's spend / all spend in the dataset
--
-- NULLIF(x, 0) avoids dividing by zero: no conversions gives a blank, not an error.


-- KPI table 1: Channel scorecard. "Which channels earn their budget?"
CREATE OR REPLACE TABLE kpi_channel_scorecard AS
SELECT
    ds.data_source_label                                                AS data_source,
    ch.channel_name,
    ch.channel_group,
    ROUND(SUM(f.spend_usd), 0)                                          AS total_spend_usd,
    ROUND(SUM(f.revenue_usd), 0)                                        AS total_revenue_usd,
    SUM(f.conversions)                                                  AS total_conversions,
    ROUND(SUM(f.spend_usd) / NULLIF(SUM(f.conversions), 0), 2)          AS cost_per_conversion_usd,
    ROUND(SUM(f.revenue_usd) / NULLIF(SUM(f.spend_usd), 0), 2)          AS revenue_per_dollar_spent,
    ROUND(100 * (SUM(f.revenue_usd) - SUM(f.spend_usd)) / NULLIF(SUM(f.spend_usd), 0), 1)
                                                                        AS return_on_spend_pct,
    ROUND(100 * SUM(f.conversions) / NULLIF(SUM(f.clicks), 0), 2)       AS click_to_conversion_rate_pct,
    ROUND(100 * SUM(f.spend_usd) / SUM(SUM(f.spend_usd)) OVER (PARTITION BY ds.data_source_label), 1)
                                                                        AS share_of_budget_pct
FROM fact_marketing_daily f
JOIN dim_channel ch     USING (channel_key)
JOIN dim_data_source ds USING (source_name)
GROUP BY ds.data_source_label, ch.channel_name, ch.channel_group
ORDER BY data_source, revenue_per_dollar_spent DESC;


-- KPI table 1b: Channel scorecard on revenue campaigns only.
-- "Judged only on the campaigns meant to make money, which channels pay back?"
-- In the MENA data, awareness campaigns (Reach, Video Views, Engagement,
-- Traffic) never record revenue, which makes awareness-heavy channels look
-- worse than they are. This table removes them for a like-for-like view.
CREATE OR REPLACE TABLE kpi_channel_scorecard_revenue_campaigns AS
SELECT
    ds.data_source_label                                                AS data_source,
    ch.channel_name,
    ch.channel_group,
    ROUND(SUM(f.spend_usd), 0)                                          AS total_spend_usd,
    ROUND(SUM(f.revenue_usd), 0)                                        AS total_revenue_usd,
    SUM(f.conversions)                                                  AS total_conversions,
    ROUND(SUM(f.spend_usd) / NULLIF(SUM(f.conversions), 0), 2)          AS cost_per_conversion_usd,
    ROUND(SUM(f.revenue_usd) / NULLIF(SUM(f.spend_usd), 0), 2)          AS revenue_per_dollar_spent,
    ROUND(100 * (SUM(f.revenue_usd) - SUM(f.spend_usd)) / NULLIF(SUM(f.spend_usd), 0), 1)
                                                                        AS return_on_spend_pct
FROM fact_marketing_daily f
JOIN dim_channel ch     USING (channel_key)
JOIN dim_data_source ds USING (source_name)
WHERE f.is_revenue_campaign
GROUP BY ALL
ORDER BY data_source, revenue_per_dollar_spent DESC;


-- KPI table 2: Market scorecard. "Which countries give us the best return?"
CREATE OR REPLACE TABLE kpi_market_scorecard AS
SELECT
    ds.data_source_label                                                AS data_source,
    co.country_name,
    co.sales_region,
    co.market_tier,
    ROUND(SUM(f.spend_usd), 0)                                          AS total_spend_usd,
    ROUND(SUM(f.revenue_usd), 0)                                        AS total_revenue_usd,
    SUM(f.conversions)                                                  AS total_conversions,
    ROUND(SUM(f.spend_usd) / NULLIF(SUM(f.conversions), 0), 2)          AS cost_per_conversion_usd,
    ROUND(SUM(f.revenue_usd) / NULLIF(SUM(f.spend_usd), 0), 2)          AS revenue_per_dollar_spent,
    ROUND(100 * (SUM(f.revenue_usd) - SUM(f.spend_usd)) / NULLIF(SUM(f.spend_usd), 0), 1)
                                                                        AS return_on_spend_pct,
    ROUND(100 * SUM(f.conversions) / NULLIF(SUM(f.clicks), 0), 2)       AS click_to_conversion_rate_pct
FROM fact_marketing_daily f
JOIN dim_country co     USING (country_code)
JOIN dim_data_source ds USING (source_name)
GROUP BY ALL
ORDER BY data_source, revenue_per_dollar_spent DESC;


-- KPI table 3: Channels by economic climate.
-- "Do some channels hold up better when the economy slows?"
-- Marketing and economy meet here through the shared country and year.
CREATE OR REPLACE TABLE kpi_channel_by_economic_climate AS
SELECT
    ds.data_source_label                                                AS data_source,
    -- Yemen has no World Bank figures for these years, so it shows as "No economic data".
    COALESCE(e.economic_climate, 'No economic data')                    AS economic_climate,
    ch.channel_name,
    COUNT(DISTINCT f.country_code)                                      AS countries,
    ROUND(SUM(f.spend_usd), 0)                                          AS total_spend_usd,
    ROUND(SUM(f.revenue_usd), 0)                                        AS total_revenue_usd,
    SUM(f.conversions)                                                  AS total_conversions,
    ROUND(SUM(f.spend_usd) / NULLIF(SUM(f.conversions), 0), 2)          AS cost_per_conversion_usd,
    ROUND(SUM(f.revenue_usd) / NULLIF(SUM(f.spend_usd), 0), 2)          AS revenue_per_dollar_spent,
    ROUND(100 * SUM(f.conversions) / NULLIF(SUM(f.clicks), 0), 2)       AS click_to_conversion_rate_pct
FROM fact_marketing_daily f
JOIN dim_date d         USING (date_key)
JOIN dim_channel ch     USING (channel_key)
JOIN dim_data_source ds USING (source_name)
LEFT JOIN fact_economy e ON e.country_code = f.country_code AND e.year = d.year
GROUP BY ALL
ORDER BY data_source, economic_climate, revenue_per_dollar_spent DESC;


-- KPI table 4: Channels by market tier.
-- "Is a channel's return different in our top markets vs the rest?"
CREATE OR REPLACE TABLE kpi_channel_by_market_tier AS
SELECT
    ds.data_source_label                                                AS data_source,
    co.market_tier,
    ch.channel_name,
    ROUND(SUM(f.spend_usd), 0)                                          AS total_spend_usd,
    ROUND(SUM(f.revenue_usd), 0)                                        AS total_revenue_usd,
    ROUND(SUM(f.spend_usd) / NULLIF(SUM(f.conversions), 0), 2)          AS cost_per_conversion_usd,
    ROUND(SUM(f.revenue_usd) / NULLIF(SUM(f.spend_usd), 0), 2)          AS revenue_per_dollar_spent
FROM fact_marketing_daily f
JOIN dim_country co     USING (country_code)
JOIN dim_channel ch     USING (channel_key)
JOIN dim_data_source ds USING (source_name)
GROUP BY ALL
ORDER BY data_source, market_tier, revenue_per_dollar_spent DESC;


-- KPI table 5: Monthly trend. "Is efficiency getting better or worse over time?"
CREATE OR REPLACE TABLE kpi_monthly_trend AS
SELECT
    ds.data_source_label                                                AS data_source,
    d.year_month,
    ROUND(SUM(f.spend_usd), 0)                                          AS total_spend_usd,
    ROUND(SUM(f.revenue_usd), 0)                                        AS total_revenue_usd,
    SUM(f.conversions)                                                  AS total_conversions,
    ROUND(SUM(f.spend_usd) / NULLIF(SUM(f.conversions), 0), 2)          AS cost_per_conversion_usd,
    ROUND(SUM(f.revenue_usd) / NULLIF(SUM(f.spend_usd), 0), 2)          AS revenue_per_dollar_spent
FROM fact_marketing_daily f
JOIN dim_date d         USING (date_key)
JOIN dim_data_source ds USING (source_name)
GROUP BY ALL
ORDER BY data_source, year_month;
