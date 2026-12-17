"""
load_bronze_s3.py

Uploads every raw file from data/raw/ to our S3 bucket under bronze/. This is
the "data lake" step: the cloud holds an untouched copy of everything we
downloaded.

Rule: bronze is never edited. If a file needs fixing, we fix it in silver.

Layout in the bucket mirrors our local folders:
    bronze/worldbank/<indicator_code>.json
    bronze/marketing/mena_digital_ads.csv
    bronze/marketing/us_campaigns.csv
    bronze/lookup/dim_channel.csv
    bronze/lookup/dim_market.csv

If the AWS keys aren't in .env yet, this step says so and skips, and the
rest of the pipeline uses data/raw/ as the bronze copy.
"""

from config import settings
from src.utils.logger import get_logger
from src.utils.s3_client import s3_is_configured, upload_file

log = get_logger(__name__)


def main():
    # Step 1: No keys, no upload. Say it clearly and move on.
    if not s3_is_configured():
        log.info("AWS keys not set in .env, skipping S3 upload. data/raw/ is the bronze copy for this run.")
        return

    # Step 2: Walk through every file in data/raw/ and upload it, keeping the
    #         same folder structure under bronze/.
    files = [p for p in settings.RAW_DIR.rglob("*") if p.is_file()]
    total_bytes = 0
    for path in files:
        s3_key = f"{settings.S3_BRONZE_PREFIX}/{path.relative_to(settings.RAW_DIR).as_posix()}"
        upload_file(path, s3_key)
        total_bytes += path.stat().st_size

    # Step 3: Summary line.
    log.info(f"Done: {len(files)} files, {total_bytes / 1_000_000:.1f} MB uploaded to bronze/")


if __name__ == "__main__":
    main()
