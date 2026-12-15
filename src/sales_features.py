"""Features from the Discogs sales history (the pages saved by hand, see src/sales_history.py).

Discogs shows at most the LAST 30 SALES of a release. For a busy record those 30 sales can cover only a few
months, so a plain count of sales would be capped. The functions here take that into account:
  * `sales_per_year` divides the sales shown by the time they span (up to today), which stays valid when capped;
  * `sales_last_12m` is flagged as a lower bound when the cap cut off the history inside the last 12 months.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

CAP = 30          # Discogs shows the last 30 sales only
RECENT_N = 10     # "recent" price = median of the latest 10 sales


def per_release_summary(sales: pd.DataFrame, today: pd.Timestamp | None = None,
                        cap: int = CAP, recent_n: int = RECENT_N) -> pd.DataFrame:
    """One row per release: how much, how often and for what price it really sold."""
    today = pd.Timestamp.today().normalize() if today is None else pd.Timestamp(today)
    s = sales.copy()
    s["order_date"] = pd.to_datetime(s["order_date"])
    s = s.sort_values(["release_id", "order_date", "sale_no"], ascending=[True, False, True])
    year_ago = today - pd.Timedelta(days=365)
    rows = []
    for rid, g in s.groupby("release_id"):
        n = len(g)
        first, last = g.order_date.min(), g.order_date.max()
        complete = n < cap
        window_years = max((today - first).days / 365.25, 1 / 12)
        rows.append({
            "release_id": rid,
            "n_sales_shown": n,
            "history_complete": complete,
            "first_sale": first,
            "last_sale": last,
            "days_since_last_sale": (today - last).days,
            "sales_per_year": n / window_years,
            "sales_last_12m": int((g.order_date >= year_ago).sum()),
            "last_12m_is_lower_bound": (not complete) and first >= year_ago,
            "median_sold_all": g.price.median(),
            "median_sold_recent": g.head(recent_n).price.median(),
            "last_sale_price": g.price.iloc[0],
        })
    return pd.DataFrame(rows)


def add_price_index(sales: pd.DataFrame) -> pd.DataFrame:
    """price_index = sale price / the record's own median sale price (1.0 = typical for that record)."""
    s = sales.copy()
    s["order_date"] = pd.to_datetime(s["order_date"])
    s["price_index"] = s["price"] / s.groupby("release_id")["price"].transform("median")
    return s


def quarterly_index(sales_idx: pd.DataFrame, start: str = "2022-01-01") -> pd.DataFrame:
    """Median price index per quarter, pooled over all records in the sample."""
    s = sales_idx[sales_idx.order_date >= start].copy()
    s["quarter"] = s.order_date.dt.to_period("Q").dt.start_time
    q = (s.groupby("quarter")
          .agg(n_sales=("price_index", "size"), n_records=("release_id", "nunique"),
               median_index=("price_index", "median"))
          .reset_index())
    return q


def trend_forecast(q: pd.DataFrame, periods: int = 2, level: float = 0.95) -> pd.DataFrame:
    """Straight-line trend through log(median index) with a prediction interval, extended `periods` quarters.
    A deliberately simple model: with ~10 records it shows direction and uncertainty, it does not predict prices."""
    x = np.arange(len(q), dtype=float)
    y = np.log(q["median_index"].to_numpy(dtype=float))
    n = len(x)
    if n < 4:
        raise ValueError("need at least 4 quarters for a trend")
    fit = stats.linregress(x, y)
    resid = y - (fit.intercept + fit.slope * x)
    s = np.sqrt((resid ** 2).sum() / (n - 2))
    sxx = ((x - x.mean()) ** 2).sum()
    t = stats.t.ppf(0.5 + level / 2, n - 2)
    x_all = np.arange(n + periods, dtype=float)
    mid = fit.intercept + fit.slope * x_all
    half = t * s * np.sqrt(1 + 1 / n + (x_all - x.mean()) ** 2 / sxx)
    quarters = list(q["quarter"]) + [q["quarter"].iloc[-1] + pd.DateOffset(months=3 * (i + 1)) for i in range(periods)]
    out = pd.DataFrame({"quarter": quarters, "trend": np.exp(mid), "lower": np.exp(mid - half),
                        "upper": np.exp(mid + half), "is_forecast": x_all >= n})
    out["yearly_change_pct"] = (np.exp(fit.slope * 4) - 1) * 100
    out["slope_p_value"] = fit.pvalue
    return out
