"""Strict CSV ingestion for fictional retail orders."""
import csv
from datetime import date
from dataclasses import dataclass
import re

FIELDS = ('order_id', 'date', 'region', 'category', 'quantity', 'unit_price', 'revenue')

@dataclass(frozen=True)
class Sale:
    order_id: str
    date: date
    region: str
    category: str
    quantity: int
    unit_price: int
    revenue: int


def load_sales(path):
    """Return typed sales; reject the entire file on a schema or row error."""
    rows = []
    with open(path, encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames is None or len(reader.fieldnames) != len(FIELDS) or set(reader.fieldnames) != set(FIELDS):
            raise ValueError('Expected exactly these columns: ' + ', '.join(FIELDS))
        try:
            for row in reader:
                try:
                    if None in row or any(v is None or not v.strip() for v in row.values()):
                        raise ValueError('missing or extra field')
                    day = date.fromisoformat(row['date'])
                    if day.isoformat() != row['date']:
                        raise ValueError('expected YYYY-MM-DD date')
                    nums = [row[k] for k in FIELDS[4:]]
                    if any(not re.fullmatch(r'[0-9]+', n) for n in nums):
                        raise ValueError('expected nonnegative integer amounts')
                    quantity, price, revenue = map(int, nums)
                    if quantity < 1:
                        raise ValueError('quantity must be positive')
                    rows.append(Sale(row['order_id'].strip(), day, row['region'].strip(), row['category'].strip(), quantity, price, revenue))
                except ValueError as exc:
                    raise ValueError(f'CSV line {reader.line_num}: {exc}') from exc
        except csv.Error as exc:
            raise ValueError(f'CSV line {reader.line_num}: {exc}') from exc
    if not rows:
        raise ValueError('CSV contains no sales records')
    return rows
