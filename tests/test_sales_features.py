import numpy as np
import pandas as pd
import pytest

from src.sales_features import add_price_index, per_release_summary, quarterly_index, trend_forecast

TODAY = pd.Timestamp("2026-12-15")


def make_sales(rid, dates, prices):
    return pd.DataFrame({"release_id": rid, "sale_no": range(len(dates)), "order_date": pd.to_datetime(dates),
                         "price": prices})


def test_complete_history_is_not_capped():
    s = make_sales(1, ["2026-11-01", "2025-01-10", "2024-03-05"], [20.0, 10.0, 30.0])
    r = per_release_summary(s, today=TODAY).iloc[0]
    assert r.history_complete and not r.last_12m_is_lower_bound
    assert r.sales_last_12m == 1 and r.median_sold_all == 20.0 and r.last_sale_price == 20.0


def test_capped_page_inside_last_12_months_is_a_lower_bound():
    dates = pd.date_range("2026-06-01", periods=30, freq="5D")          # 30 sales within 6 months
    r = per_release_summary(make_sales(2, dates, [10.0] * 30), today=TODAY).iloc[0]
    assert not r.history_complete and r.last_12m_is_lower_bound and r.sales_last_12m == 30
    assert r.sales_per_year > 30                                          # rate uses the window, not the cap


def test_capped_page_reaching_back_over_a_year_is_exact():
    dates = pd.date_range("2024-01-01", periods=30, freq="30D")
    r = per_release_summary(make_sales(3, dates, [5.0] * 30), today=TODAY).iloc[0]
    assert not r.last_12m_is_lower_bound


def test_recent_median_uses_latest_sales():
    s = make_sales(4, [f"2026-0{m}-01" for m in range(1, 10)] + ["2020-01-01"] * 3, [50.0] * 9 + [1.0] * 3)
    r = per_release_summary(s, today=TODAY, recent_n=5).iloc[0]
    assert r.median_sold_recent == 50.0 and r.median_sold_all == 50.0


def test_price_index_is_relative_to_the_records_own_median():
    s = pd.concat([make_sales(1, ["2025-01-01"] * 3, [10.0, 20.0, 30.0]),
                   make_sales(2, ["2025-01-01"] * 3, [100.0, 200.0, 300.0])])
    idx = add_price_index(s)
    assert idx.groupby("release_id").price_index.median().tolist() == [1.0, 1.0]


def test_trend_forecast_extends_and_flags_forecast():
    q = pd.DataFrame({"quarter": pd.date_range("2024-01-01", periods=8, freq="QS"),
                      "median_index": np.exp(np.linspace(0, 0.2, 8)) * [1, 1.02, .98, 1.01, 1, .99, 1.02, 1]})
    f = trend_forecast(q, periods=2)
    assert len(f) == 10 and f.is_forecast.sum() == 2
    assert (f.lower <= f.trend).all() and (f.trend <= f.upper).all()
    assert f.yearly_change_pct.iloc[0] > 0
    with pytest.raises(ValueError):
        trend_forecast(q.head(3))


def test_quarterly_index_pools_records():
    s = add_price_index(pd.concat([make_sales(1, ["2025-01-05", "2025-02-05", "2025-04-05"], [10, 10, 20]),
                                   make_sales(2, ["2025-01-20", "2025-05-02", "2025-06-02"], [5, 5, 5])]))
    q = quarterly_index(s, start="2025-01-01")
    assert q.n_sales.tolist() == [3, 3] and q.n_records.tolist() == [2, 2]
