"""Generate the synthetic sales dataset used by the demo dashboard.

The data is fictional. It is generated with a fixed seed so the dataset is
reproducible, and it includes realistic patterns (year-over-year growth,
seasonality, weekend effects, regional and channel differences, discounts) so
the dashboard has something meaningful to show.

Usage:
    python scripts/generate_data.py            # writes data/sales.csv
    python scripts/generate_data.py --rows 20000 --output data/big.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42

CATALOG = {
    "Electronics": [("Wireless Earbuds", 59), ("Smart Watch", 189), ("Bluetooth Speaker", 45), ("Laptop Stand", 35), ("Power Bank", 29)],
    "Home & Kitchen": [("Coffee Maker", 89), ("Air Fryer", 119), ("Knife Set", 64), ("Bed Linen Set", 49), ("Desk Lamp", 32)],
    "Fashion": [("Denim Jacket", 79), ("Sneakers", 95), ("Leather Belt", 25), ("Wool Scarf", 22), ("Backpack", 55)],
    "Sports & Outdoors": [("Yoga Mat", 28), ("Running Shoes", 110), ("Water Bottle", 15), ("Dumbbell Set", 75), ("Camping Tent", 145)],
    "Beauty": [("Face Serum", 34), ("Hair Dryer", 69), ("Perfume", 85), ("Skincare Kit", 58), ("Makeup Brush Set", 24)],
}

# Relative order volume per region and its typical online share.
REGIONS = {
    "Istanbul": (0.36, 0.62),
    "Ankara": (0.18, 0.55),
    "Izmir": (0.15, 0.52),
    "Bursa": (0.09, 0.45),
    "Antalya": (0.12, 0.48),
    "Adana": (0.10, 0.40),
}

# Seasonality multiplier per month (Jan..Dec): summer peak and a strong Q4.
MONTH_FACTOR = np.array([0.85, 0.80, 0.92, 0.95, 1.00, 1.05, 1.08, 1.02, 0.97, 1.05, 1.30, 1.45])

# Category popularity shifts with the season (index 0 = winter, 1 = summer).
CATEGORY_WEIGHTS = {
    "Electronics": (0.30, 0.24),
    "Home & Kitchen": (0.22, 0.18),
    "Fashion": (0.22, 0.20),
    "Sports & Outdoors": (0.10, 0.24),
    "Beauty": (0.16, 0.14),
}


def generate(rows: int = 12_000, start: str = "2024-01-01", end: str = "2025-12-31", seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = pd.date_range(start, end, freq="D")

    # Daily weight = growth trend x seasonality x weekend effect.
    progress = np.linspace(0, 1, len(days))
    growth = 1 + 0.35 * progress  # ~35% growth over the period
    season = MONTH_FACTOR[days.month - 1]
    weekend = np.where(days.dayofweek >= 5, 1.15, 1.0)
    weights = growth * season * weekend
    order_days = rng.choice(days, size=rows, p=weights / weights.sum())

    region_names = list(REGIONS)
    region_p = np.array([REGIONS[r][0] for r in region_names])
    regions = rng.choice(region_names, size=rows, p=region_p / region_p.sum())

    online_share = np.array([REGIONS[r][1] for r in regions])
    # The online share grows by ~10 points over the period.
    order_progress = (pd.DatetimeIndex(order_days) - days[0]).days / (days[-1] - days[0]).days
    channels = np.where(rng.random(rows) < online_share + 0.10 * order_progress, "Online", "Store")

    months = pd.DatetimeIndex(order_days).month
    summer = ((months >= 5) & (months <= 8)).astype(int)
    category_names = list(CATEGORY_WEIGHTS)
    categories = np.empty(rows, dtype=object)
    for is_summer in (0, 1):
        mask = summer == is_summer
        p = np.array([CATEGORY_WEIGHTS[c][is_summer] for c in category_names])
        categories[mask] = rng.choice(category_names, size=mask.sum(), p=p / p.sum())

    products, list_prices = [], []
    for category in categories:
        name, price = CATALOG[category][rng.integers(len(CATALOG[category]))]
        products.append(name)
        list_prices.append(price)

    list_prices = np.array(list_prices, dtype=float)
    # Small price drift (inflation) and per-order noise.
    unit_prices = np.round(list_prices * (1 + 0.12 * order_progress) * rng.normal(1, 0.03, rows), 2)
    quantities = rng.choice([1, 1, 1, 1, 2, 2, 3, 4], size=rows)

    # Discounts are more common in November (sales season) and online.
    is_november = months == 11
    discount_p = np.where(is_november, 0.55, 0.18) + np.where(channels == "Online", 0.07, 0)
    discounts = np.where(rng.random(rows) < discount_p, rng.choice([0.05, 0.10, 0.15, 0.20, 0.25], size=rows), 0.0)

    revenue = np.round(unit_prices * quantities * (1 - discounts), 2)

    df = pd.DataFrame(
        {
            "order_date": pd.DatetimeIndex(order_days).date,
            "region": regions,
            "channel": channels,
            "category": categories,
            "product": products,
            "unit_price": unit_prices,
            "quantity": quantities,
            "discount": discounts,
            "revenue": revenue,
            "customer_id": [f"C{n:05d}" for n in rng.integers(1, 4_500, size=rows)],
        }
    )
    df = df.sort_values("order_date", kind="stable").reset_index(drop=True)
    df.insert(0, "order_id", [f"SO-{n:06d}" for n in range(1, rows + 1)])
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rows", type=int, default=12_000)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent.parent / "data" / "sales.csv")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    df = generate(rows=args.rows, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    print(f"Wrote {len(df):,} rows to {args.output}")


if __name__ == "__main__":
    main()
