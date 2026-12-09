"""Derived columns for the analysis and the dashboard (one place, so notebook and Tableau agree)."""
from __future__ import annotations

import numpy as np
import pandas as pd

PRICE_TIERS = [0, 5, 10, 20, 50, np.inf]
PRICE_TIER_LABELS = ["< 5", "5-10", "10-20", "20-50", "50+"]


def format_group(fmt: str) -> str:
    f = str(fmt)
    for key, group in (('7"', '7"'), ('10"', '10"'), ('12"', '12"'), ("LP", "LP"), ("CD", "CD")):
        if key in f:
            return group
    return "Other"


def add_features(df: pd.DataFrame, price_hi: float = 15.0, demand_hi: float | None = None) -> pd.DataFrame:
    """price_hi: lowest asking price (EUR) from which a record counts as 'high value'.
    demand_hi: want-per-listing from which demand counts as 'high' (default: top quarter of the collection)."""
    df = df.copy()
    df["first_added"] = pd.to_datetime(df["first_added"], errors="coerce")
    df["primary_genre"] = df["genres"].fillna("").str.split(", ").str[0].replace("", pd.NA)
    df["primary_style"] = df["styles"].fillna("").str.split(", ").str[0].replace("", pd.NA)
    df["decade"] = (df["released_year"] // 10 * 10).astype("Int64")
    df["format_group"] = df["format"].map(format_group)
    if "copies_sellable" not in df:                                 # older exports: derive from keep
        df["copies_sellable"] = np.where(df["keep"] == 1, 0, df["copies"])
    df["floor_value"] = df["lowest_price"] * df["copies"]          # asking-price floor, NOT a sale price
    df["sellable_value"] = df["lowest_price"] * df["copies_sellable"]
    df["want_have_ratio"] = df["community_want"] / df["community_have"]
    df["want_per_listing"] = df["community_want"] / df["num_for_sale"].clip(lower=1)
    df["price_tier"] = pd.cut(df["lowest_price"], PRICE_TIERS, labels=PRICE_TIER_LABELS, right=False)
    demand_hi = df["want_per_listing"].quantile(0.75) if demand_hi is None else demand_hi
    high_price = df["lowest_price"] >= price_hi
    high_demand = df["want_per_listing"] >= demand_hi
    quad = np.select(
        [df["keep"] == 1, df["lowest_price"].isna(), high_price & high_demand, high_price & ~high_demand, ~high_price & high_demand],
        ["Keep (not for sale)", "No price", "High value, high demand", "High value, low demand", "Low value, high demand"],
        default="Low value, low demand")
    df["sell_segment"] = quad
    df["sell_candidate"] = (df["copies_sellable"] > 0) & df["lowest_price"].notna()
    return df
