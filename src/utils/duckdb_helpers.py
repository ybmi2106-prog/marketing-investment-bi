"""
duckdb_helpers.py

Two small helpers every transform script needs:
    connect()       opens our local DuckDB database file
    run_sql_file()  runs one of the .sql files in sql/ and logs it

Keeping them here means the transform scripts stay short and read like a
list of steps.
"""

import duckdb

from config import settings
from src.utils.logger import get_logger

log = get_logger(__name__)


def connect():
    """Open (or create) data/marketing_bi.duckdb."""
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(settings.DUCKDB_FILE))


def run_sql_file(con, relative_path):
    """Run a file like 'silver/silver_marketing.sql' from the sql/ folder."""
    path = settings.SQL_DIR / relative_path
    con.execute(path.read_text(encoding="utf-8"))
    log.info(f"Ran sql/{relative_path}")


def count(con, table):
    """Row count of a table, used all over the logs and the quality report."""
    return con.execute(f"SELECT COUNT(*) FROM {table}").fetchall()[0][0]
