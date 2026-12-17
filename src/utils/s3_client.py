"""
s3_client.py

One place that knows how to talk to our AWS S3 bucket. The other scripts just
call upload_file() and don't need to care about AWS details.

It reads the AWS keys and bucket name from the .env file, so no secrets are
ever written into the code.

If the keys aren't filled in yet, s3_is_configured() returns False and the
pipeline carries on with the local copies in data/raw/, so you can still run
everything on your laptop.
"""

import os

from dotenv import load_dotenv

from src.utils.logger import get_logger

log = get_logger(__name__)

REQUIRED_KEYS = ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_REGION", "S3_BUCKET"]


def s3_is_configured():
    """True when every AWS value we need is filled in in .env."""
    # override=True makes .env win over any AWS keys already set on the
    # machine (some laptops and cloud tools set their own), so we always
    # use the project's keys.
    load_dotenv(override=True)
    return all(os.getenv(key) for key in REQUIRED_KEYS)


def get_s3_client():
    """Create a boto3 S3 client using the keys in .env."""

    # Step 1: Load .env and make sure nothing is missing, with a message that
    #         names the missing key instead of a long AWS error.
    load_dotenv(override=True)
    missing = [key for key in REQUIRED_KEYS if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Missing from .env: {missing}")

    # Step 2: Build the client. We import boto3 here so the rest of the
    #         pipeline works even on a laptop that hasn't installed it yet.
    import boto3

    return boto3.client(
        "s3",
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        region_name=os.getenv("AWS_REGION"),
    )


def upload_file(local_path, s3_key):
    """Upload one file from the laptop to the bucket, e.g. bronze/marketing/us_campaigns.csv."""
    bucket = os.getenv("S3_BUCKET")
    get_s3_client().upload_file(str(local_path), bucket, s3_key)
    size_mb = os.path.getsize(local_path) / 1_000_000
    log.info(f"Uploaded {size_mb:.1f} MB to s3://{bucket}/{s3_key}")
