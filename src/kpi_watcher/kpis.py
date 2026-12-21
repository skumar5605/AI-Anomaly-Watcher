"""Calculate daily business KPIs from validated SQLite orders."""
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd


def daily_kpis(path: str | Path, *, region: str | None = None) -> pd.DataFrame:
    """Return one row per observed sales date, sorted chronologically.

    Revenue is in whole INR; one stored row represents one order. Average
    order value is revenue divided by order count without rounding. When
    provided, region matches an exact region label. Missing dates are not
    treated as zero sales, because the source may be incomplete.
    """
    query = """
        SELECT date,
               SUM(revenue) AS revenue,
               COUNT(*) AS orders,
               CAST(SUM(revenue) AS REAL) / COUNT(*) AS average_order_value
        FROM sales
    """
    params = ()
    if region is not None:
        query += " WHERE region = ?"
        params = (region,)
    query += " GROUP BY date ORDER BY date"
    # Read-only mode avoids accidentally creating an empty database.
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        result = pd.read_sql_query(query, connection, params=params)
    result["date"] = pd.to_datetime(result["date"], format="%Y-%m-%d")
    return result.astype({
        "revenue": "int64",
        "orders": "int64",
        "average_order_value": "float64",
    })
