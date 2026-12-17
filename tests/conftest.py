"""
conftest.py

pytest loads this automatically before any test. It opens the DuckDB file the
pipeline builds and shares it with every test, read-only, so tests can never
change the data they're checking.

If the pipeline hasn't been run yet there's nothing to test, so the tests
skip with a message telling you to run it first.
"""

import duckdb
import pytest

from config import settings


@pytest.fixture(scope="session")
def con():
    if not settings.DUCKDB_FILE.exists():
        pytest.skip("No database yet. Run `python run_pipeline.py` first.")
    connection = duckdb.connect(str(settings.DUCKDB_FILE), read_only=True)
    yield connection
    connection.close()


def scalar(con, sql):
    """Run a query that returns one number and hand back that number."""
    return con.execute(sql).fetchall()[0][0]
