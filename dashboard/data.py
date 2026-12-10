"""Loading, validation and filtering of sales data."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import IO

import pandas as pd

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sales.csv"

REQUIRED_COLUMNS = ["order_date", "region", "channel", "category", "product", "quantity", "revenue"]
OPTIONAL_COLUMNS = ["order_id", "unit_price", "discount", "customer_id"]
NUMERIC_COLUMNS = ["quantity", "revenue", "unit_price", "discount"]


class DataValidationError(ValueError):
    """Raised when an uploaded file does not match the expected schema."""


def load_sales(source: str | Path | IO[bytes] = DEFAULT_DATA_PATH) -> pd.DataFrame:
    """Read a sales CSV from a path or file-like object and return a clean DataFrame."""
    try:
        raw = pd.read_csv(source)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DataValidationError(f"Could not read the file as CSV: {exc}") from exc
    return clean_sales(raw)


def clean_sales(df: pd.DataFrame) -> pd.DataFrame:
    """Validate the schema and normalise types.

    - Column names are trimmed and lower-cased.
    - Dates and numbers are parsed; rows where they cannot be parsed are dropped.
    - Text columns are stripped of surrounding whitespace.
    """
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataValidationError(f"Missing required column(s): {', '.join(missing)}")

    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    for column in NUMERIC_COLUMNS:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")
    for column in ["region", "channel", "category", "product"]:
        df[column] = df[column].astype("string").str.strip()

    df = df.dropna(subset=["order_date", "quantity", "revenue", "region", "channel", "category", "product"])
    if df.empty:
        raise DataValidationError("The file has no valid rows after cleaning.")

    if "order_id" not in df.columns:
        df.insert(0, "order_id", [f"ROW-{i:06d}" for i in range(1, len(df) + 1)])

    return df.sort_values("order_date").reset_index(drop=True)


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    regions: list[str] = field(default_factory=list)
    channels: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)


def apply_filters(df: pd.DataFrame, filters: Filters, *, ignore_dates: bool = False) -> pd.DataFrame:
    """Return rows matching the filters. Empty selections mean "all"."""
    mask = pd.Series(True, index=df.index)
    if not ignore_dates:
        mask &= df["order_date"].dt.date.between(filters.start, filters.end)
    if filters.regions:
        mask &= df["region"].isin(filters.regions)
    if filters.channels:
        mask &= df["channel"].isin(filters.channels)
    if filters.categories:
        mask &= df["category"].isin(filters.categories)
    return df[mask]
