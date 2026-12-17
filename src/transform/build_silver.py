"""
build_silver.py

Turns the raw bronze data into clean, consistent "silver" tables using
DuckDB. Python here is just the driver: the cleaning rules themselves are
written in SQL in sql/silver/, so you can read them as a list of rules.

What happens:
    1. Make the bronze data visible to DuckDB as tables:
         - the two marketing CSVs (from S3 if keys are set, otherwise data/raw/)
         - the World Bank records (from MongoDB if set, otherwise the raw JSON)
         - our two lookup tables
    2. Run sql/silver/silver_marketing.sql and sql/silver/silver_worldbank.sql.
    3. Rows that break a rule are not deleted. They go to a quarantine table
       with a plain-English reason, so we can show what we set aside and why.

Output tables in DuckDB:
    silver_marketing, quarantine_marketing
    silver_worldbank, quarantine_worldbank
Also saved as Parquet in data/silver/.
"""

import json
import os

import pandas as pd

from config import settings
from src.utils.duckdb_helpers import connect, count, run_sql_file
from src.utils.logger import get_logger
from src.utils.mongo_client import get_collection, mongo_is_configured
from src.utils.s3_client import s3_is_configured

log = get_logger(__name__)


def bronze_path(relative_path):
    """Where a bronze file lives: on S3 when we have keys, otherwise in data/raw/."""
    if s3_is_configured():
        return f"s3://{os.getenv('S3_BUCKET')}/{settings.S3_BRONZE_PREFIX}/{relative_path}"
    return str(settings.RAW_DIR / relative_path)


def enable_s3(con):
    """Let DuckDB read s3:// paths directly, using the keys in .env."""
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(
        "CREATE OR REPLACE SECRET s3_bronze (TYPE S3, KEY_ID ?, SECRET ?, REGION ?)",
        [os.getenv("AWS_ACCESS_KEY_ID"), os.getenv("AWS_SECRET_ACCESS_KEY"), os.getenv("AWS_REGION")],
    )


def load_marketing_bronze(con):
    """Make each marketing CSV a DuckDB table called bronze_<source_name>."""

    # We read every column as text (all_varchar). Turning text into numbers
    # and dates is a cleaning rule, so it belongs in the SQL, where we can
    # catch and quarantine the values that don't convert.
    for source in settings.MARKETING_SOURCES:
        name = source["source_name"]
        path = bronze_path(f"marketing/{name}.csv")
        con.execute(
            f"CREATE OR REPLACE TABLE bronze_{name} AS "
            f"SELECT * FROM read_csv(?, header = true, all_varchar = true)",
            [path],
        )
        log.info(f"bronze_{name}: {count(con, f'bronze_{name}'):,} rows from {path}")


def load_worldbank_bronze(con):
    """Make the World Bank records a flat DuckDB table called bronze_worldbank."""

    # Step 1: Get the records. MongoDB is our document store for this source,
    #         so we read from there when it's set up. Otherwise we read the
    #         same records from the raw JSON files.
    if mongo_is_configured():
        records = list(get_collection(settings.MONGO_WORLDBANK_COLLECTION).find({}, {"_id": 0}))
        where = "MongoDB"
    else:
        records = []
        for path in sorted(settings.RAW_WORLDBANK_DIR.glob("*.json")):
            with open(path, encoding="utf-8") as f:
                records.extend(json.load(f)["records"])
        where = "data/raw/worldbank/"

    # Step 2: Flatten the nested JSON. Each record has small objects inside it
    #         (country, indicator), and we only need four plain fields.
    flat = pd.DataFrame(
        {
            "country_code": [r.get("countryiso3code") for r in records],
            "indicator_code": [r["indicator"]["id"] for r in records],
            "year": [r.get("date") for r in records],
            "value": [r.get("value") for r in records],
        }
    )

    # Step 3: Hand the DataFrame to DuckDB as a table.
    con.register("worldbank_df", flat)
    con.execute("CREATE OR REPLACE TABLE bronze_worldbank AS SELECT * FROM worldbank_df")
    con.unregister("worldbank_df")
    log.info(f"bronze_worldbank: {len(flat)} records from {where}")


def load_lookups(con):
    """Our hand-written lookup tables (source C)."""
    con.execute(
        "CREATE OR REPLACE TABLE lookup_channel AS SELECT * FROM read_csv(?, header = true, all_varchar = true)",
        [bronze_path("lookup/dim_channel.csv")],
    )
    con.execute(
        "CREATE OR REPLACE TABLE lookup_market AS SELECT * FROM read_csv(?, header = true, all_varchar = true)",
        [bronze_path("lookup/dim_market.csv")],
    )
    log.info(f"Lookups: {count(con, 'lookup_channel')} channel labels, {count(con, 'lookup_market')} market labels")


def main():
    # Step 1: Connect to DuckDB, and switch on S3 reading if we have keys.
    con = connect()
    if s3_is_configured():
        enable_s3(con)

    # Step 2: Make all bronze data available as tables.
    load_marketing_bronze(con)
    load_worldbank_bronze(con)
    load_lookups(con)

    # Step 3: Run the cleaning rules.
    run_sql_file(con, "silver/silver_marketing.sql")
    run_sql_file(con, "silver/silver_worldbank.sql")

    # Step 4: Show what came out the other side.
    for table in ["silver_marketing", "quarantine_marketing", "silver_worldbank", "quarantine_worldbank"]:
        log.info(f"{table}: {count(con, table):,} rows")

    # Step 5: Save each silver table as Parquet.
    settings.SILVER_DIR.mkdir(parents=True, exist_ok=True)
    for table in ["silver_marketing", "silver_worldbank"]:
        out = settings.SILVER_DIR / f"{table}.parquet"
        con.execute(f"COPY {table} TO '{out}' (FORMAT PARQUET)")
    log.info("Saved silver tables to data/silver/")
    con.close()


if __name__ == "__main__":
    main()
