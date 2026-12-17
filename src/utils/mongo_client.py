"""
mongo_client.py

One place that knows how to connect to our MongoDB Atlas cluster. Any script
that needs Mongo calls get_collection() and gets back a ready-to-use
collection, without repeating connection code everywhere.

The connection string (MONGO_URI) comes from .env, never from the code. If it
isn't set yet, mongo_is_configured() returns False and the pipeline reads the
World Bank data from the local JSON files instead.

Quick connection check (prints what's in the collection):
    python -m src.utils.mongo_client
"""

import os

import certifi
from dotenv import load_dotenv

from config import settings


def mongo_is_configured():
    """True when MONGO_URI is filled in in .env."""
    load_dotenv(override=True)
    return bool(os.getenv("MONGO_URI", "").strip())


def get_mongo_client():
    """Open a connection to MongoDB Atlas using MONGO_URI from .env."""

    # Step 1: Read MONGO_URI and stop with a clear message if it's missing.
    load_dotenv(override=True)
    uri = os.getenv("MONGO_URI", "").strip().strip('"').strip("'")
    if not uri:
        raise RuntimeError("MONGO_URI is missing from .env")
    if "<password>" in uri or "<db_password>" in uri:
        raise RuntimeError("MONGO_URI still has the <db_password> placeholder in it. Put your real password there.")

    # Step 2: Create the client. tlsCAFile points at certifi's certificate
    #         bundle, which avoids the "CERTIFICATE_VERIFY_FAILED" error that
    #         Python on macOS often gives when connecting to Atlas.
    from pymongo import MongoClient
    from pymongo.errors import OperationFailure, ServerSelectionTimeoutError

    client = MongoClient(uri, serverSelectionTimeoutMS=10_000, tlsCAFile=certifi.where())

    # Step 3: Send a quick "ping" so a wrong password or a blocked IP shows up
    #         right away, not halfway through a load.
    try:
        client.admin.command("ping")
    except OperationFailure as error:
        raise RuntimeError(
            "MongoDB rejected the login. Check the username and password in MONGO_URI "
            "(Atlas > Database Access). If the password has symbols like @ : / ? #, "
            "make a new one with only letters and numbers."
        ) from error
    except ServerSelectionTimeoutError as error:
        raise RuntimeError(
            "Couldn't reach the MongoDB cluster. In Atlas > Network Access, add 0.0.0.0/0 "
            "(or your current IP), wait a minute for it to turn Active, and try again."
        ) from error
    return client


def get_collection(collection_name):
    """Return one collection from our database, e.g. worldbank_indicators."""
    return get_mongo_client()[settings.MONGO_DB_NAME][collection_name]


def main():
    """Connect, ping, and show how many World Bank documents are stored."""
    if not mongo_is_configured():
        print("MONGO_URI is not set in .env yet.")
        return

    collection = get_collection(settings.MONGO_WORLDBANK_COLLECTION)
    print(f"Connected to MongoDB Atlas. Database: {settings.MONGO_DB_NAME}")
    print(f"{collection.full_name}: {collection.count_documents({})} documents")

    sample = collection.find_one({}, {"_id": 0})
    if sample:
        print(
            f"Sample: {sample['country']['value']}, {sample['indicator']['value']}, "
            f"{sample['date']} = {sample['value']}"
        )


if __name__ == "__main__":
    main()
