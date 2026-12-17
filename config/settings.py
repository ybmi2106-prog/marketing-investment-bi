"""
settings.py

All the fixed values the pipeline needs live here, so nobody has to hunt
through five scripts to change a country list or a bucket folder name.

What goes in here:  plain constants (indicator codes, countries, folder names).
What never goes in here:  passwords, keys or connection strings. Those live in
your .env file, which git ignores. See .env.example for the list.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Folders on your laptop
# ---------------------------------------------------------------------------
# PROJECT_ROOT is the top of the repo. Everything else is built from it so the
# scripts work no matter which folder you run them from.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# data/ is our local scratch space. It is gitignored, so nothing in here ever
# ends up on GitHub.
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"          # exact copies of what we downloaded
RAW_WORLDBANK_DIR = RAW_DIR / "worldbank"
RAW_MARKETING_DIR = RAW_DIR / "marketing"
RAW_LOOKUP_DIR = RAW_DIR / "lookup"
SILVER_DIR = DATA_DIR / "silver"    # cleaned Parquet files
GOLD_DIR = DATA_DIR / "gold"        # star schema Parquet + CSV for Tableau

# The SQL files that DuckDB runs, kept in their own folder so they're easy to read
SQL_DIR = PROJECT_ROOT / "sql"

# Source C: the lookup tables we write ourselves
LOOKUP_DIR = PROJECT_ROOT / "config" / "lookups"
CHANNEL_LOOKUP_CSV = LOOKUP_DIR / "dim_channel.csv"
MARKET_LOOKUP_CSV = LOOKUP_DIR / "dim_market.csv"

# DuckDB keeps everything in one local file. Delete it and the pipeline rebuilds it.
DUCKDB_FILE = DATA_DIR / "marketing_bi.duckdb"

# ---------------------------------------------------------------------------
# Source A: World Bank API
# ---------------------------------------------------------------------------
WORLDBANK_BASE_URL = "https://api.worldbank.org/v2"

# How long to wait for the API before giving up, and how many times to retry
# when it has a bad moment (it sometimes returns a 502 for no reason).
HTTP_TIMEOUT_SECONDS = 60
HTTP_RETRIES = 3

# Which economic indicators we pull. The key is our friendly name, the value
# is the World Bank's code for it.
# Note: the World Bank doesn't publish consumer confidence, so we use GDP
# growth and inflation as our two "how is the economy doing" signals.
WORLDBANK_INDICATORS = {
    "gdp_growth_pct": "NY.GDP.MKTP.KD.ZG",   # GDP growth, annual %
    "inflation_pct": "FP.CPI.TOTL.ZG",       # Inflation, consumer prices, annual %
}

# Every country that appears in our marketing data, as ISO 3-letter codes.
# Every country_code in config/lookups/dim_market.csv must be in this list.
WORLDBANK_COUNTRIES = [
    "ARE", "SAU", "QAT", "KWT", "BHR", "OMN",   # Gulf
    "EGY", "MAR",                               # North Africa
    "IRQ", "JOR", "LBN", "YEM",                 # Levant and Iraq / Yemen
    "USA",                                      # United States
]

# The marketing data covers 2021 to 2025, so that's the economy window too.
START_YEAR = 2021
END_YEAR = 2025

# ---------------------------------------------------------------------------
# Source B: marketing performance data (two datasets, stacked in silver)
# ---------------------------------------------------------------------------
# Both datasets started life on Kaggle. We download them from public mirrors
# on HuggingFace because that needs no Kaggle login.
#
# source_name is the label that follows every row all the way to gold, so we
# can always say which dataset a number came from.
MARKETING_SOURCES = [
    {
        "source_name": "mena_digital_ads",
        "description": "Daily digital ad performance in 12 Middle East and North Africa markets, 2023 to 2025",
        "kaggle_original": "https://www.kaggle.com/datasets/alinaboulsi/digital-marketing-performance-dataset",
        "huggingface_dataset": "jason1966/alinaboulsi_digital-marketing-performance-dataset",
        "file_in_repo": "digital_marketing_dataset_30k.csv",
    },
    {
        "source_name": "us_campaigns",
        "description": "Campaign results across 5 US cities, 2021",
        "kaggle_original": "https://www.kaggle.com/datasets/manishabhatt22/marketing-campaign-performance-dataset",
        "huggingface_dataset": "federicomoreno/marketing-campaign-performance-200k",
        "file_in_repo": "data/marketing_campaign_dataset.csv",
    },
]
HUGGINGFACE_API_URL = "https://huggingface.co/api/datasets"
HUGGINGFACE_DOWNLOAD_URL = "https://huggingface.co/datasets"

# ---------------------------------------------------------------------------
# Where things land in the cloud
# ---------------------------------------------------------------------------
# Folder names ("prefixes") inside the S3 bucket. The bucket name itself comes
# from .env because it's tied to your AWS account.
S3_BRONZE_PREFIX = "bronze"
S3_GOLD_PREFIX = "gold"

# MongoDB database and collection names (not secret, just names)
MONGO_DB_NAME = "marketing_bi"
MONGO_WORLDBANK_COLLECTION = "worldbank_indicators"
