"""
extract_worldbank.py  (Source A)

Downloads economic indicators (GDP growth, inflation) for our countries from
the free World Bank API and saves the answers exactly as they came back, as
JSON files in data/raw/worldbank/.

Why we keep the raw JSON untouched: it is our bronze copy. If we later find a
mistake in a cleaning rule, we fix the SQL and rebuild from these files,
without calling the API again.

Output:  data/raw/worldbank/<indicator_code>.json  (one file per indicator)
Next step:  load_bronze_s3.py uploads these files, load_bronze_mongo.py puts
            them into MongoDB.

Run on its own with:  python -m src.extract.extract_worldbank
"""

import json
from datetime import datetime, timezone

from config import settings
from src.utils.http import get_with_retry
from src.utils.logger import get_logger

log = get_logger(__name__)


def fetch_indicator(indicator_code):
    """Call the World Bank API for one indicator across all our countries.

    Returns (metadata, records): the API's own summary of the result (total
    rows, last updated date) and the list of data records, untouched.
    """

    # Step 1: Build the URL. The World Bank lets us ask for many countries at
    #         once by joining their codes with ";", e.g. USA;GBR;DEU.
    countries = ";".join(settings.WORLDBANK_COUNTRIES)
    url = f"{settings.WORLDBANK_BASE_URL}/country/{countries}/indicator/{indicator_code}"
    params = {
        "format": "json",
        "date": f"{settings.START_YEAR}:{settings.END_YEAR}",
        "per_page": 1000,
        "page": 1,
    }

    all_records = []
    first_page_metadata = None

    while True:
        # Step 2: Ask for one page of results.
        response = get_with_retry(url, params=params)
        body = response.json()

        # Step 3: A normal answer is a list of two things: [summary, records].
        #         If something is wrong (a bad indicator code, for example) the
        #         API still answers 200 but sends back only a message, so we
        #         check for that and stop with a clear error.
        if not isinstance(body, list) or len(body) < 2:
            raise RuntimeError(f"World Bank API returned an error for {indicator_code}: {body}")

        page_metadata, records = body[0], body[1] or []
        if first_page_metadata is None:
            first_page_metadata = page_metadata

        all_records.extend(records)
        log.info(
            f"{indicator_code}: page {page_metadata['page']} of {page_metadata['pages']}, "
            f"{len(records)} records"
        )

        # Step 4: The summary tells us how many pages there are. Keep going
        #         until we've collected all of them.
        if page_metadata["page"] >= page_metadata["pages"]:
            break
        params["page"] += 1

    return first_page_metadata, all_records


def save_raw_json(indicator_code, url_used, metadata, records):
    """Write one indicator's records to data/raw/worldbank/<indicator_code>.json."""

    # Step 1: Make sure the output folder exists.
    settings.RAW_WORLDBANK_DIR.mkdir(parents=True, exist_ok=True)
    output_path = settings.RAW_WORLDBANK_DIR / f"{indicator_code}.json"

    # Step 2: Wrap the records with a little context: where they came from and
    #         when. The records themselves are written exactly as received.
    payload = {
        "source": "World Bank Indicators API",
        "indicator_code": indicator_code,
        "request_url": url_used,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "api_metadata": metadata,
        "records": records,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    # Step 3: Log how many records we saved. We'll compare this number later
    #         with what lands in MongoDB and in silver.
    log.info(f"Saved {len(records)} records to {output_path.relative_to(settings.PROJECT_ROOT)}")
    return output_path


def main():
    log.info(
        f"Fetching {len(settings.WORLDBANK_INDICATORS)} indicators for "
        f"{len(settings.WORLDBANK_COUNTRIES)} countries, {settings.START_YEAR} to {settings.END_YEAR}"
    )

    total_records = 0

    # Step 1: Loop over every indicator we listed in config/settings.py.
    for friendly_name, indicator_code in settings.WORLDBANK_INDICATORS.items():
        log.info(f"Fetching {friendly_name} ({indicator_code})")

        # Step 2: Fetch it from the API and save the raw JSON.
        metadata, records = fetch_indicator(indicator_code)
        url_used = (
            f"{settings.WORLDBANK_BASE_URL}/country/{';'.join(settings.WORLDBANK_COUNTRIES)}"
            f"/indicator/{indicator_code}?format=json&date={settings.START_YEAR}:{settings.END_YEAR}"
        )
        save_raw_json(indicator_code, url_used, metadata, records)
        total_records += len(records)

    # Step 3: A one-line summary so the pipeline log is easy to scan.
    log.info(f"Done: {len(settings.WORLDBANK_INDICATORS)} indicators, {total_records} records in total")


if __name__ == "__main__":
    main()
