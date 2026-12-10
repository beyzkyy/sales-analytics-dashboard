from datetime import date

import pandas as pd
import pytest

from dashboard.metrics import choose_frequency, compute_kpis, pct_change, previous_period, revenue_by, revenue_over_time, top_products


@pytest.fixture
def orders() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": ["A", "B", "C", "D"],
            "order_date": pd.to_datetime(["2025-01-05", "2025-01-20", "2025-02-03", "2025-02-10"]),
            "region": ["Istanbul", "Ankara", "Istanbul", "Izmir"],
            "channel": ["Online", "Store", "Online", "Online"],
            "category": ["Electronics", "Fashion", "Electronics", "Beauty"],
            "product": ["Smart Watch", "Sneakers", "Smart Watch", "Perfume"],
            "quantity": [1, 2, 1, 3],
            "revenue": [200.0, 100.0, 200.0, 100.0],
            "customer_id": ["C1", "C2", "C1", "C3"],
        }
    )


def test_compute_kpis(orders):
    kpis = compute_kpis(orders)

    assert kpis.revenue == 600.0
    assert kpis.orders == 4
    assert kpis.units == 7
    assert kpis.avg_order_value == 150.0
    assert kpis.customers == 3


def test_compute_kpis_on_empty_data_does_not_divide_by_zero(orders):
    kpis = compute_kpis(orders.iloc[0:0])

    assert kpis.revenue == 0
    assert kpis.avg_order_value == 0


def test_kpis_without_customer_column(orders):
    assert compute_kpis(orders.drop(columns="customer_id")).customers is None


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (date(2025, 2, 1), date(2025, 2, 28), (date(2025, 1, 4), date(2025, 1, 31))),
        (date(2025, 1, 1), date(2025, 12, 31), (date(2024, 1, 2), date(2024, 12, 31))),  # 365 days back; 2024 has 366
        (date(2025, 3, 10), date(2025, 3, 10), (date(2025, 3, 9), date(2025, 3, 9))),
    ],
)
def test_previous_period_has_same_length_and_ends_the_day_before(start, end, expected):
    prev = previous_period(start, end)

    assert prev == expected
    assert (prev[1] - prev[0]) == (end - start)


@pytest.mark.parametrize(("current", "previous", "expected"), [(120, 100, 0.2), (80, 100, -0.2), (50, 0, None), (50, None, None)])
def test_pct_change(current, previous, expected):
    result = pct_change(current, previous)
    if expected is None:
        assert result is None
    else:
        assert result == pytest.approx(expected)


def test_revenue_over_time_by_month(orders):
    out = revenue_over_time(orders, "MS")

    assert out["period"].dt.strftime("%Y-%m").tolist() == ["2025-01", "2025-02"]
    assert out["revenue"].tolist() == [300.0, 300.0]


def test_revenue_over_time_split_by_channel(orders):
    out = revenue_over_time(orders, "MS", by="channel")
    jan = out[out["period"] == "2025-01-01"].set_index("channel")["revenue"]

    assert jan.to_dict() == {"Online": 200.0, "Store": 100.0}


def test_revenue_by_sorts_descending_and_shares_sum_to_one(orders):
    out = revenue_by(orders, "region")

    assert out["region"].tolist()[0] == "Istanbul"
    assert out["revenue"].is_monotonic_decreasing
    assert out["share"].sum() == pytest.approx(1.0)
    assert out.set_index("region").loc["Istanbul", "orders"] == 2


def test_top_products_ranks_from_one(orders):
    out = top_products(orders, n=2)

    assert list(out.index) == [1, 2]
    assert out.iloc[0]["product"] == "Smart Watch"
    assert out.iloc[0]["revenue"] == 400.0


@pytest.mark.parametrize(
    ("days", "expected"),
    [(1, "D"), (45, "D"), (46, "W"), (180, "W"), (181, "MS"), (730, "MS")],
)
def test_choose_frequency(days, expected):
    start = date(2025, 1, 1)
    end = start + pd.Timedelta(days=days - 1)

    assert choose_frequency(start, end)[0] == expected
