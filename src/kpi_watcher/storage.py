"""Validate and atomically append retail orders to SQLite."""
import sqlite3
from contextlib import closing
from dataclasses import astuple

SCHEMA = '''CREATE TABLE IF NOT EXISTS sales (
 order_id TEXT PRIMARY KEY NOT NULL, date TEXT NOT NULL,
 region TEXT NOT NULL, category TEXT NOT NULL,
 quantity INTEGER NOT NULL CHECK(quantity > 0),
 unit_price INTEGER NOT NULL CHECK(unit_price >= 0),
 revenue INTEGER NOT NULL CHECK(revenue = quantity * unit_price)
)'''


def store_sales(path, sales):
    """Reject invalid batches and conflicting IDs; identical replays are no-ops."""
    records = {}
    for sale in sales:
        row = astuple(sale)
        row = (row[0], row[1].isoformat(), *row[2:])
        if row[0] in records:
            raise ValueError(f'Duplicate order ID: {row[0]}')
        if sale.quantity <= 0 or sale.unit_price < 0 or sale.revenue != sale.quantity * sale.unit_price:
            raise ValueError(f'Invalid revenue or quantity: {row[0]}')
        records[row[0]] = row
    if not records:
        raise ValueError('Empty batch')
    inserted = 0
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute(SCHEMA)
        for key, row in records.items():
            existing = conn.execute('SELECT * FROM sales WHERE order_id = ?', (key,)).fetchone()
            if existing is not None:
                if existing != row:
                    raise ValueError(f'Conflicting stored order: {key}')
                continue
            conn.execute('INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?, ?)', row)
            inserted += 1
    return inserted
