"""
extract_lookup.py  (Source C)

Reads the lookup tables we wrote by hand in config/lookups/:
    dim_channel.csv  turns each dataset's channel label into one business
                     channel name (e.g. "Facebook", "Instagram" and "Meta"
                     all become "Meta (Facebook & Instagram)") with its group
    dim_market.csv   maps each market label (a country like "KSA" or a US city
                     like "Chicago") to a country code, sales region and tier

The market file is the glue of the whole project. The marketing data talks
about countries and cities in its own spelling, the World Bank talks about
ISO country codes, and this table is the shared key that lets us put spend
and the economy on the same chart.

This script checks the files are sane and copies them into data/raw/lookup/
so all three sources follow the same path into bronze.

Output:  data/raw/lookup/dim_channel.csv, data/raw/lookup/dim_market.csv

Run on its own with:  python -m src.extract.extract_lookup
"""

import shutil

import pandas as pd

from config import settings
from src.utils.logger import get_logger

log = get_logger(__name__)

# Each lookup file, the column that must be unique in it, and the columns it must have.
LOOKUPS = [
    (settings.CHANNEL_LOOKUP_CSV, "source_channel_name", ["source_channel_name", "channel_name", "channel_group", "is_paid"]),
    (settings.MARKET_LOOKUP_CSV, "source_market_name", ["source_market_name", "country_code", "country_name", "sales_region", "market_tier"]),
]


def validate_lookup(path, key_column, required_columns):
    """Make sure a lookup file has the right columns and no blank or duplicate keys."""

    # Step 1: Read the CSV as text, so nothing gets converted behind our back.
    df = pd.read_csv(path, dtype=str, keep_default_na=False)

    # Step 2: Check every column we rely on later is there.
    missing = [c for c in required_columns if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name} is missing column(s): {missing}")

    # Step 3: The key column can't have blanks or repeats. A repeated key would
    #         match the same marketing row twice and double-count its spend.
    blanks = df[df[key_column].str.strip() == ""]
    if not blanks.empty:
        raise ValueError(f"{path.name} has {len(blanks)} row(s) with an empty {key_column}")

    repeats = df[df[key_column].duplicated(keep=False)][key_column].unique().tolist()
    if repeats:
        raise ValueError(f"{path.name} has duplicate {key_column} value(s): {repeats}")

    log.info(f"{path.name}: {len(df)} rows, {key_column} is unique")
    return df


def check_markets_match_worldbank(market_df):
    """Every country in dim_market must be one we actually fetch from the World Bank."""

    # If a market points at a country we don't download, its marketing rows
    # would have no economy data to join to. Better to catch that here.
    not_fetched = sorted(set(market_df["country_code"]) - set(settings.WORLDBANK_COUNTRIES))
    if not_fetched:
        raise ValueError(
            f"dim_market.csv uses country codes we don't fetch from the World Bank: {not_fetched}. "
            f"Add them to WORLDBANK_COUNTRIES in config/settings.py."
        )
    log.info("Every country in dim_market.csv is in the World Bank country list")


def main():
    settings.RAW_LOOKUP_DIR.mkdir(parents=True, exist_ok=True)

    for path, key_column, required_columns in LOOKUPS:
        # Step 1: Validate the file.
        df = validate_lookup(path, key_column, required_columns)

        # Step 2: For the market table, also check it lines up with Source A.
        if path == settings.MARKET_LOOKUP_CSV:
            check_markets_match_worldbank(df)

        # Step 3: Copy the file as is into data/raw/lookup/.
        destination = settings.RAW_LOOKUP_DIR / path.name
        shutil.copyfile(path, destination)
        log.info(f"Copied to {destination.relative_to(settings.PROJECT_ROOT)}")

    log.info(f"Done: {len(LOOKUPS)} lookup files saved to data/raw/lookup/")


if __name__ == "__main__":
    main()
