"""
export_gold.py

Saves every gold table so the dashboard and the cloud have a copy:
    data/gold/<table>.parquet   compact, keeps data types
    data/gold/<table>.csv       easy for Tableau to open
and, when the AWS keys are set, uploads both to S3 under gold/.
"""

from config import settings
from src.transform.build_gold import GOLD_TABLES
from src.utils.duckdb_helpers import connect
from src.utils.logger import get_logger
from src.utils.s3_client import s3_is_configured, upload_file

log = get_logger(__name__)

EXPORT_TABLES = GOLD_TABLES + ["quality_report", "quality_quarantine_reasons"]


def main():
    con = connect()
    settings.GOLD_DIR.mkdir(parents=True, exist_ok=True)
    upload = s3_is_configured()

    for table in EXPORT_TABLES:
        # Step 1: Write Parquet and CSV for each table.
        for fmt, options in [("parquet", "FORMAT PARQUET"), ("csv", "HEADER, DELIMITER ','")]:
            out = settings.GOLD_DIR / f"{table}.{fmt}"
            con.execute(f"COPY {table} TO '{out}' ({options})")

            # Step 2: Copy it to S3 too, if we can.
            if upload:
                upload_file(out, f"{settings.S3_GOLD_PREFIX}/{out.name}")

    con.close()
    where = "data/gold/ and S3" if upload else "data/gold/ (S3 skipped, no keys in .env)"
    log.info(f"Exported {len(EXPORT_TABLES)} tables to {where}")


if __name__ == "__main__":
    main()
