"""
extract_marketing.py  (Source B)

Downloads our two marketing performance datasets and saves each one exactly
as it came, in data/raw/marketing/:

    mena_digital_ads   30,000 daily ad rows, 12 Middle East & North Africa markets, 2023 to 2025
    us_campaigns       200,000 campaign rows, 5 US cities, 2021

Both started on Kaggle. We pull them from public copies on HuggingFace so the
pipeline doesn't need a Kaggle login. The list lives in config/settings.py
(MARKETING_SOURCES), so adding a third dataset is one more entry there.

We don't clean anything here on purpose. The two files use different column
names and formats, and lining them up is the silver step's job
(sql/silver/silver_marketing.sql). The raw files always show what the
source really gave us.

Output:  data/raw/marketing/<source_name>.csv
Next step:  load_bronze_s3.py uploads these files to S3.

Run on its own with:  python -m src.extract.extract_marketing
"""

import os

import pandas as pd
from dotenv import load_dotenv

from config import settings
from src.utils.http import get_with_retry
from src.utils.logger import get_logger

log = get_logger(__name__)


def auth_headers():
    """Both datasets are public. If one ever needs a login, put HF_TOKEN in .env."""
    load_dotenv(override=True)
    token = os.getenv("HF_TOKEN")
    return {"Authorization": f"Bearer {token}"} if token else None


def download_csv(source):
    """Download one dataset's CSV into data/raw/marketing/<source_name>.csv."""

    # Step 1: Make sure the output folder exists. We name the file after the
    #         source, so it's obvious which dataset it is.
    settings.RAW_MARKETING_DIR.mkdir(parents=True, exist_ok=True)
    output_path = settings.RAW_MARKETING_DIR / f"{source['source_name']}.csv"

    # Step 2: Build the download link and stream the file down in 1 MB chunks,
    #         so a big file doesn't have to fit in memory all at once.
    url = (
        f"{settings.HUGGINGFACE_DOWNLOAD_URL}/{source['huggingface_dataset']}"
        f"/resolve/main/{source['file_in_repo']}"
    )
    log.info(f"Downloading {source['source_name']}: {source['description']}")
    response = get_with_retry(url, stream=True, headers=auth_headers())

    bytes_written = 0
    with open(output_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            f.write(chunk)
            bytes_written += len(chunk)

    # Step 3: Log the size so we can see at a glance that the whole file arrived.
    log.info(f"Saved {bytes_written / 1_000_000:.1f} MB to {output_path.relative_to(settings.PROJECT_ROOT)}")
    return output_path


def quick_profile(csv_path):
    """Take a first look at a file so we know what needs cleaning."""

    # Step 1: Read everything as text on purpose, so pandas doesn't quietly
    #         "fix" values and hide problems from us.
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    log.info(f"Profile of {csv_path.name}: {len(df):,} rows, {len(df.columns)} columns")

    # Step 2: For each column, how many values are empty, how many different
    #         values there are, and one example.
    for column in df.columns:
        empty = int((df[column].str.strip() == "").sum())
        distinct = df[column].nunique()
        example = df[column].iloc[0] if len(df) else ""
        log.info(f"  {column:<22} empty={empty:<6} distinct={distinct:<7} e.g. {example!r}")

    # Step 3: Exact duplicate rows become a cleaning rule in silver.
    log.info(f"  Exact duplicate rows: {int(df.duplicated().sum()):,}")

    # Step 4: The channel and market values have to match config/lookups/,
    #         so print them out for checking.
    for column in df.columns:
        if column.lower() in ("platform", "channel_used", "country", "location"):
            values = sorted(df[column].unique())
            log.info(f"  Distinct {column} ({len(values)}): {values}")

    return len(df)


def main():
    total_rows = 0

    # Step 1: Download and profile every dataset listed in settings.
    for source in settings.MARKETING_SOURCES:
        local_path = download_csv(source)
        total_rows += quick_profile(local_path)

    # Step 2: One summary line for the pipeline log.
    log.info(f"Done: {len(settings.MARKETING_SOURCES)} datasets, {total_rows:,} rows in total")


if __name__ == "__main__":
    main()
