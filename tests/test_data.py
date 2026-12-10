import io
from datetime import date

import pandas as pd
import pytest

from dashboard.data import DataValidationError, Filters, apply_filters, clean_sales, load_sales

VALID_CSV = """order_id,order_date,region,channel,category,product,quantity,revenue
1,2025-01-01,Istanbul,Online,Electronics,Smart Watch,1,189
2,2025-01-15,Ankara,Store,Fashion,Sneakers,2,190
3,2025-02-01,Izmir,Online,Beauty,Perfume,1,85
"""


def test_bundled_sample_dataset_loads():
    df = load_sales()

    assert len(df) > 1000
    assert pd.api.types.is_datetime64_any_dtype(df["order_date"])
    assert (df["revenue"] >= 0).all()


def test_loads_csv_from_file_like_object():
    df = load_sales(io.BytesIO(VALID_CSV.encode()))

    assert len(df) == 3
    assert df["revenue"].sum() == 464


def test_column_names_are_normalised():
    csv = VALID_CSV.replace("order_date", " Order_Date ").replace("revenue", "REVENUE")

    df = load_sales(io.BytesIO(csv.encode()))

    assert "order_date" in df.columns and "revenue" in df.columns


def test_missing_required_columns_are_reported():
    csv = "order_date,region\n2025-01-01,Istanbul\n"

    with pytest.raises(DataValidationError, match="channel, category, product, quantity, revenue"):
        load_sales(io.BytesIO(csv.encode()))


def test_rows_with_invalid_dates_or_numbers_are_dropped():
    csv = VALID_CSV + "4,not-a-date,Bursa,Online,Fashion,Belt,1,25\n5,2025-02-02,Bursa,Online,Fashion,Belt,one,25\n"

    df = load_sales(io.BytesIO(csv.encode()))

    assert len(df) == 3


def test_empty_file_raises_a_readable_error():
    with pytest.raises(DataValidationError, match="Could not read"):
        load_sales(io.BytesIO(b""))


def test_order_id_is_generated_when_missing():
    df = clean_sales(pd.read_csv(io.StringIO(VALID_CSV)).drop(columns="order_id"))

    assert df["order_id"].tolist() == ["ROW-000001", "ROW-000002", "ROW-000003"]


@pytest.fixture
def sample() -> pd.DataFrame:
    return load_sales(io.BytesIO(VALID_CSV.encode()))


def test_date_filter_is_inclusive(sample):
    out = apply_filters(sample, Filters(start=date(2025, 1, 1), end=date(2025, 1, 15)))

    assert out["order_id"].tolist() == [1, 2]


def test_empty_selection_means_all(sample):
    out = apply_filters(sample, Filters(start=date(2025, 1, 1), end=date(2025, 12, 31)))

    assert len(out) == 3


def test_filters_combine_with_and(sample):
    out = apply_filters(sample, Filters(date(2025, 1, 1), date(2025, 12, 31), regions=["Istanbul", "Izmir"], channels=["Online"], categories=["Beauty"]))

    assert out["product"].tolist() == ["Perfume"]
