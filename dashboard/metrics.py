"""Business metrics and aggregations, kept free of any UI code so they are easy to test."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd


@dataclass(frozen=True)
class Kpis:
    revenue: float
    orders: int
    units: int
    avg_order_value: float
    customers: int | None


def compute_kpis(df: pd.DataFrame) -> Kpis:
    orders = df["order_id"].nunique()
    revenue = float(df["revenue"].sum())
    return Kpis(
        revenue=revenue,
        orders=int(orders),
        units=int(df["quantity"].sum()),
        avg_order_value=revenue / orders if orders else 0.0,
        customers=int(df["customer_id"].nunique()) if "customer_id" in df.columns else None,
    )


def previous_period(start: date, end: date) -> tuple[date, date]:
    """The period of equal length immediately before [start, end]."""
    length = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    return prev_end - timedelta(days=length - 1), prev_end


def pct_change(current: float, previous: float) -> float | None:
    """Relative change, or None when there is no previous value to compare with."""
    if not previous:
        return None
    return (current - previous) / previous


def revenue_over_time(df: pd.DataFrame, freq: str = "MS", by: str | None = None) -> pd.DataFrame:
    """Revenue per period (``MS`` = month, ``W`` = week, ``D`` = day), optionally split by a column."""
    keys = [pd.Grouper(key="order_date", freq=freq)] + ([by] if by else [])
    out = df.groupby(keys, observed=True)["revenue"].sum().reset_index()
    return out.rename(columns={"order_date": "period"})


def revenue_by(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Revenue, orders and share of total per value of ``column``, largest first."""
    out = (
        df.groupby(column, observed=True)
        .agg(revenue=("revenue", "sum"), orders=("order_id", "nunique"))
        .sort_values("revenue", ascending=False)
        .reset_index()
    )
    total = out["revenue"].sum()
    out["share"] = out["revenue"] / total if total else 0.0
    return out


def top_products(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    out = (
        df.groupby(["product", "category"], observed=True)
        .agg(revenue=("revenue", "sum"), units=("quantity", "sum"), orders=("order_id", "nunique"))
        .sort_values("revenue", ascending=False)
        .head(n)
        .reset_index()
    )
    out.index = range(1, len(out) + 1)
    return out


def choose_frequency(start: date, end: date) -> tuple[str, str]:
    """Pick a sensible time bucket for the selected range: (pandas freq, label)."""
    days = (end - start).days + 1
    if days <= 45:
        return "D", "day"
    if days <= 180:
        return "W", "week"
    return "MS", "month"
