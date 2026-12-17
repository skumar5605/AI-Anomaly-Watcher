"""Reproducible fictional retail orders with separate anomaly ground truth."""
import argparse
import csv
from datetime import date, timedelta
from pathlib import Path
from random import Random

FIELDS = ('order_id', 'date', 'region', 'category', 'quantity', 'unit_price', 'revenue')
REGIONS = ('North', 'South', 'East', 'West')
PRICES = {'Grocery': 250, 'Clothing': 900, 'Electronics': 3500}


def generate(seed=42, start=date(2026, 1, 1), days=90):
    if days < 60:
        raise ValueError('At least 60 days are required')
    rng = Random(seed)
    rows, truth = [], []
    for offset in range(days):
        day = start + timedelta(days=offset)
        for region in REGIONS:
            count = rng.randint(18, 24) + (5 if day.weekday() >= 5 else 0)
            if offset == 40 and region == 'West':
                count = 3
                truth.append((day.isoformat(), region, 'order_drop'))
            if offset == 55 and region == 'North':
                count = 80
                truth.append((day.isoformat(), region, 'order_spike'))
            for _ in range(count):
                category = rng.choice(tuple(PRICES))
                quantity = rng.randint(1, 4)
                price = PRICES[category] + rng.randint(-50, 50)
                rows.append((f'ORD-{len(rows)+1:06d}', day.isoformat(), region,
                             category, quantity, price, quantity * price))
    return rows, truth


def write_dataset(directory, seed=42, days=90):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    rows, truth = generate(seed=seed, days=days)
    for name, header, records in [('sales.csv', FIELDS, rows),
                                  ('anomaly_truth.csv', ('date', 'region', 'event'), truth)]:
        with (directory / name).open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(records)
    return len(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='data/raw')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--days', type=int, default=90)
    args = parser.parse_args()
    print(f'Wrote {write_dataset(args.output, args.seed, args.days)} fictional orders')
