"""
run_pipeline.py

The one command that runs the whole project from start to finish:

    python run_pipeline.py

It runs each step in order and stops the moment one fails, so we never build
gold on top of a broken silver. Each step is its own script in src/, which
means you can also run any single step on its own while you work on it,
for example:  python -m src.extract.extract_worldbank

Order:
    1. Extract    get raw data from all three sources      (src/extract/)
    2. Bronze     upload raw files to S3, JSON to MongoDB   (src/load/)
    3. Silver     clean, stack, quarantine bad rows         (src/transform/build_silver.py)
    4. Quality    check every row is accounted for          (src/transform/quality_report.py)
    5. Gold       star schema and KPIs                      (src/transform/build_gold.py)
    6. Export     Parquet + CSV locally (and to S3)         (src/transform/export_gold.py)
    7. Tests      run pytest
"""

import sys
import time

import pytest

from src.extract import extract_lookup, extract_marketing, extract_worldbank
from src.load import load_bronze_mongo, load_bronze_s3
from src.transform import build_gold, build_silver, export_gold, quality_report
from src.utils.logger import get_logger

log = get_logger("run_pipeline")

# The steps in the order they run: (a name for the log, the function to call).
# To add a step, add one line here.
STEPS = [
    ("Extract World Bank economy data (A)", extract_worldbank.main),
    ("Extract marketing datasets (B)", extract_marketing.main),
    ("Extract lookup tables (C)", extract_lookup.main),
    ("Upload bronze to S3", load_bronze_s3.main),
    ("Load World Bank into MongoDB", load_bronze_mongo.main),
    ("Build silver", build_silver.main),
    ("Quality report", quality_report.main),
    ("Build gold", build_gold.main),
    ("Export gold", export_gold.main),
]


def main():
    pipeline_start = time.time()

    # Step 1: Run each step in order, timing it.
    for number, (name, step) in enumerate(STEPS, start=1):
        log.info(f"=== Step {number} of {len(STEPS)}: {name} ===")
        step_start = time.time()
        try:
            step()
        except Exception as error:
            # Step 2: If anything fails, say which step and stop right here.
            log.info(f"FAILED at '{name}': {error}")
            sys.exit(1)
        log.info(f"{name} finished in {time.time() - step_start:.1f}s")

    # Step 3: Run the tests. If any fail, the pipeline counts as failed.
    log.info("=== Running tests ===")
    if pytest.main(["-q", "tests"]) != 0:
        log.info("FAILED: some tests did not pass")
        sys.exit(1)

    # Step 4: Done.
    log.info(f"Pipeline finished in {time.time() - pipeline_start:.0f}s. Gold tables are in data/gold/")


if __name__ == "__main__":
    main()
