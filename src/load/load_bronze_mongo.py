"""
load_bronze_mongo.py

Takes the World Bank JSON files and stores them in MongoDB Atlas, one document
per country, indicator and year, as they came from the API.

Why MongoDB for this source: the API answers in nested JSON (country and
indicator are little objects inside each record). A document database keeps
that shape as it is, and we can still query it by field.

Collection:  marketing_bi.worldbank_indicators

If MONGO_URI isn't in .env yet, this step says so and skips.
"""

import json

from pymongo import UpdateOne

from config import settings
from src.utils.logger import get_logger
from src.utils.mongo_client import get_collection, mongo_is_configured

log = get_logger(__name__)


def main():
    # Step 1: No connection string, no load.
    if not mongo_is_configured():
        log.info("MONGO_URI not set in .env, skipping MongoDB load. Silver will read the local JSON files.")
        return

    collection = get_collection(settings.MONGO_WORLDBANK_COLLECTION)
    records_in_files = 0

    # Step 2: Read each JSON file and upsert every record. Upsert means
    #         "insert if new, replace if it's already there", keyed on country,
    #         indicator and year, so running the pipeline twice never creates
    #         duplicates.
    for path in sorted(settings.RAW_WORLDBANK_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            records = json.load(f)["records"]

        operations = [
            UpdateOne(
                {
                    "countryiso3code": r["countryiso3code"],
                    "indicator.id": r["indicator"]["id"],
                    "date": r["date"],
                },
                {"$set": r},
                upsert=True,
            )
            for r in records
        ]
        if operations:
            collection.bulk_write(operations)
        records_in_files += len(records)
        log.info(f"Loaded {len(records)} records from {path.name}")

    # Step 3: Compare what's in Mongo with what was in the files.
    in_mongo = collection.count_documents({})
    log.info(f"Done: {records_in_files} records in files, {in_mongo} documents in MongoDB")


if __name__ == "__main__":
    main()
