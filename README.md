# Where Should the Next Marketing Dollar Go?

**Marketing investment efficiency for a VP of Revenue.** We compare what each channel costs, what it brings back, and how that changes from market to market and when the economy is strong or weak. The analysis covers 230,000 rows of campaign data across 13 countries.

---

## 1. The business question

> **To help a VP of Revenue decide where to put marketing budget, we measure cost per conversion, revenue per dollar spent and conversion rate by channel, market and economic climate from 2021 to 2025, using two marketing performance datasets, World Bank economic data and our own channel and market lookup tables.**

**Who it's for:** a VP of Revenue (GTM / RevOps) who owns the marketing budget and needs to defend where it goes.

**What we measure.** Every ratio is total divided by total, so a $50 test never weighs as much as a $50,000 campaign.

| KPI | How it's calculated | The question it answers |
|---|---|---|
| **Cost per conversion** | total spend ÷ total conversions | What does one new customer or lead cost us on this channel? |
| **Revenue per dollar spent** | total revenue ÷ total spend | For every $1 we put in, how many come back? |
| **Return on spend** | (revenue − spend) ÷ spend | Is the channel making or losing money, and by how much? |
| **Click-to-conversion rate** | total conversions ÷ total clicks | How good is the channel at turning interest into customers? |
| **Share of budget** | channel spend ÷ total spend | Is our money going where the returns are? |

This project describes what happened. It doesn't forecast results.

## 2. Key findings

These come from the **MENA digital ads data** (12 markets, 2023 to 2025). The US data turned out not to separate channels at all (see the last bullet).

- **Google Search is the only MENA channel that pays back across all campaigns.** It returns **$3.78 for every $1** at **$12.66 per conversion**. Every social and display channel returns less than it costs. On sales and lead campaigns alone, Search returns **$12.66 per $1**, against $2.12 for Meta, the next best.
- **LinkedIn takes 20% of the MENA budget but returns $0.11 per $1.** A conversion there costs **$457, 36 times** what one costs on Google Search.
- **Search holds up best when economies shrink.** In contracting economies it returned **$4.36 per $1**, compared with $3.60 in slow-growth markets and $3.70 in strong-growth markets.
- **Market returns vary widely.** Oman ($1.36 per $1), Lebanon ($1.29) and Kuwait ($1.28) lead. Qatar ($0.84), Bahrain ($0.92) and Egypt ($0.92) lose money.
- **The US 2021 data shows almost no difference between channels.** Every channel lands at about $6.01 per $1 and $284 per conversion, so it can't guide a channel decision. We kept it for scale and for the US market view, and we say this openly.

## 3. Dashboard

There are two versions, built from the same gold tables:

- **Streamlit** (`dashboard/app.py`): interactive in the browser. Run `streamlit run dashboard/app.py`. Page titles update to state the finding for whatever you filter.
- **Tableau** (`dashboard/marketing_investment.twbx`): opens in Tableau Desktop with every KPI table already connected and a sheet named for each chart. Rebuild it with `python dashboard/build_tableau_workbook.py`.

Both follow the same three pages: **Overview** (what happened?), **Drivers** (why?) and **Data quality** (can we trust the numbers?). The page plan is in [`dashboard/README.md`](dashboard/README.md).

Screenshots of the Tableau version:

**Page 1: Overview**

![Overview dashboard](dashboard/screenshots/1_overview.png)

**Page 2: Drivers**

![Drivers dashboard](dashboard/screenshots/2_drivers.png)

**Page 3: Data quality**

![Data quality dashboard](dashboard/screenshots/3_quality.png)

## 4. Architecture

```
 A  World Bank API (JSON) ─────┬─► S3 bronze/worldbank/
                               └─► MongoDB Atlas (worldbank_indicators)
 B  MENA digital ads CSV ──────┬─► S3 bronze/marketing/
    US campaigns CSV ──────────┘
 C  Our lookup CSVs ───────────► S3 bronze/lookup/
                                        │
                                        ▼
            DuckDB:  bronze ─► silver (stack both datasets, clean, quarantine)
                                        │
                                        ▼
                              gold (star schema + KPI tables)
                                        │
                                        ▼
            Parquet + CSV in data/gold/ (and S3 gold/) ─► Tableau dashboard
```

If the AWS and MongoDB keys aren't in `.env`, the pipeline still runs end to end and uses `data/raw/` as its bronze copy. The full diagram lives in [`docs/`](docs/).
To set up MongoDB Atlas, follow [`docs/mongodb-atlas-setup.md`](docs/mongodb-atlas-setup.md).

## 5. Data sources

| | Source | Original | Format | Rows | Stored in | What it gives us |
|---|---|---|---|---|---|---|
| A | World Bank Indicators API | [api.worldbank.org](https://api.worldbank.org/v2) | JSON | 130 | S3 + MongoDB | GDP growth and inflation for 13 countries, 2021 to 2025 |
| B1 | MENA digital ads | [Kaggle](https://www.kaggle.com/datasets/alinaboulsi/digital-marketing-performance-dataset) (via a [HuggingFace mirror](https://huggingface.co/datasets/jason1966/alinaboulsi_digital-marketing-performance-dataset)) | CSV | 30,000 | S3 | Daily spend, clicks, conversions and revenue by platform in 12 MENA markets, 2023 to 2025 |
| B2 | US campaigns | [Kaggle](https://www.kaggle.com/datasets/manishabhatt22/marketing-campaign-performance-dataset) (via a [HuggingFace mirror](https://huggingface.co/datasets/federicomoreno/marketing-campaign-performance-200k)) | CSV | 200,000 | S3 | Campaign cost, clicks, conversion rate and ROI by channel in 5 US cities, 2021 |
| C | Channel and market lookups (written by us) | [`config/lookups/`](config/lookups/) | CSV | 12 + 17 | Repo + S3 | One business name per channel, and the country, region and tier for every market |

**How the sources connect:** `dim_market.csv` maps every market label in the marketing data ("KSA", "Chicago") to an ISO country code. The World Bank uses the same codes, so that code is the shared key between marketing results and the economy.

**How the two marketing datasets are stacked:** both are translated into one shape in `sql/silver/silver_marketing.sql`, and every row keeps a `source_name`. The US data doesn't record conversions or revenue directly, so we derive them: conversions = clicks × conversion rate, and revenue = spend × (1 + ROI).

## 6. Data model

A star schema. The two fact tables never join each other directly; they meet through `dim_country` and `dim_date`.

```
                 dim_channel     dim_data_source
                       \            /
   dim_date ─── fact_marketing_daily ─── dim_country
      │                                      │
      └──────────── fact_economy ────────────┘
                   (by year)        (by country)
```

| Table | Type | One row means... |
|---|---|---|
| `fact_marketing_daily` | Fact | one channel, in one market, on one day, for one campaign objective, from one dataset (73,440 rows) |
| `fact_economy` | Fact | one country in one year, with an "economic climate" label (Contracting, Slow growth, Strong growth) |
| `dim_date` | Dimension | one calendar day |
| `dim_channel` | Dimension | one business channel (e.g. Facebook, Instagram and Meta all become "Meta (Facebook & Instagram)") |
| `dim_country` | Dimension | one country, with its sales region and market tier |
| `dim_data_source` | Dimension | one of the two marketing datasets |

**KPI tables** (ready for Tableau): `kpi_channel_scorecard`, `kpi_channel_scorecard_revenue_campaigns`, `kpi_market_scorecard`, `kpi_channel_by_economic_climate`, `kpi_channel_by_market_tier`, `kpi_monthly_trend`.

## 7. Data quality

| Source | Rows received | Set aside | Repeats removed | Kept | All accounted for? |
|---|---|---|---|---|---|
| MENA digital ads | 30,000 | 0 | 0 | 30,000 | ✅ |
| US campaigns | 200,000 | 0 | 0 | 200,000 | ✅ |
| World Bank | 130 | 12 | 0 | 118 | ✅ |

The 12 World Bank rows were set aside because no figure has been published yet: Yemen for every year, and 2025 inflation for Qatar and the US. Bad rows are never deleted. They go to a `quarantine_*` table with a plain-English reason.

The marketing data passed every rule we wrote: no negative spend, no more conversions than clicks, no more clicks than impressions, and every channel and market recognised. That's typical of synthetic data, and the rules stay in place for real data.

**What the 14 tests check** ([`tests/`](tests/)):
- no record is counted twice, in silver or at the fact table's grain
- no negative money, and the funnel makes sense (impressions ≥ clicks ≥ conversions)
- every fact row links to a date, channel and country
- every row received is set aside, removed or kept
- cost per conversion is total ÷ total (checked against a hand calculation)
- total spend in gold matches silver to the cent
- budget shares add up to 100%

## 8. Repo structure

```
marketing-investment-bi/
├── config/
│   ├── settings.py              countries, indicators, dataset list, folders (no secrets)
│   └── lookups/                 source C: dim_channel.csv, dim_market.csv
├── src/
│   ├── extract/                 one script per source, saves raw data untouched
│   │   ├── extract_worldbank.py
│   │   ├── extract_marketing.py
│   │   └── extract_lookup.py
│   ├── load/                    lands raw data in the cloud (bronze)
│   │   ├── load_bronze_s3.py
│   │   └── load_bronze_mongo.py
│   ├── transform/               runs the SQL that builds silver and gold
│   │   ├── build_silver.py
│   │   ├── quality_report.py
│   │   ├── build_gold.py
│   │   └── export_gold.py
│   └── utils/                   shared helpers: logger, http, s3_client, mongo_client, duckdb_helpers
├── sql/
│   ├── silver/                  cleaning rules: silver_marketing.sql, silver_worldbank.sql
│   └── gold/                    gold.sql (star schema), kpis.sql (KPI tables)
├── tests/                       14 pytest checks for silver, gold and KPIs
├── dashboard/                   Streamlit app, Tableau workbook, screenshots
├── data/                        local files only, never on GitHub
├── docs/                        Miro export, diagrams
├── run_pipeline.py              runs every step in order, then the tests
├── requirements.txt
├── .env.example                 which keys you need (no real values)
└── .gitignore
```

## 9. How to run it

```bash
git clone https://github.com/ybmi2106-prog/marketing-investment-bi.git
cd marketing-investment-bi
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # optional: add AWS and MongoDB keys to use the cloud

python run_pipeline.py           # about a minute with S3, 10 seconds without: extract, bronze, silver, quality, gold, export, tests
pytest                           # run the tests on their own
streamlit run dashboard/app.py   # open the interactive dashboard
```

For Tableau, open `dashboard/marketing_investment.twbx`.

## 10. Design decisions and why

| Decision | Why |
|---|---|
| Two marketing datasets, stacked | Gives 230k rows and 13 countries, enough to compare markets and economic climates. `source_name` keeps them apart. |
| KPIs always split by dataset | The US campaigns run at budgets about 200 times larger. Pooling them would drown out the MENA results. |
| A "revenue campaigns only" view | In the MENA data, awareness campaigns never record revenue. Without this view, channels used mostly for awareness look worse than they are. |
| DuckDB, not Spark | The data is about 35 MB. One laptop does it in seconds. |
| ELT, not ETL | Raw data stays untouched in bronze, so we can change a rule and rebuild without downloading again. |
| MongoDB for World Bank data | The API returns nested JSON, and a document store keeps it as it is. |
| SQL files for business rules | A reviewer can read the rules as a list, separate from the Python plumbing. |
| Quarantine, never delete | We can always show what we set aside and why. |
| Star schema | Simple joins, and it's the shape Tableau handles best. |

## 11. Limitations and next steps

- **Both marketing datasets are synthetic.** They work well for showing the method, but the findings describe these datasets, not real markets.
- **The US data has no channel differences** (every channel returns about $6 per $1), so it adds scale but no channel insight.
- **The US conversions and revenue are derived** from conversion rate and ROI, not recorded directly.
- **Economic data is yearly.** Effects within a year aren't visible, and the World Bank has no figures for Yemen.
- **Consumer confidence isn't included.** The World Bank doesn't publish it. OECD does, for some countries.
- Next steps: add real ad-platform exports, monthly economic data, and a scheduled daily run.

## 12. AI use

I used an AI assistant (Claude) during this project. I chose the business question, the datasets, the tech stack and the cloud setup, and I ran the pipeline against my own AWS and MongoDB accounts. The assistant helped me draft the Python scripts, SQL, tests, Tableau workbook, documentation and slides, and explained each step so I could check and present it. My prompt log is available on request.

## 13. Author

Yomi ([@ybmi2106-prog](https://github.com/ybmi2106-prog))
