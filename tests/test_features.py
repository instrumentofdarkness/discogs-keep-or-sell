import numpy as np
import pandas as pd

from src.features import add_features, format_group


def test_format_group():
    assert format_group('2x12", Album') == '12"'
    assert format_group("LP, Album") == "LP"
    assert format_group('7", 45 RPM') == '7"'
    assert format_group("Cassette") == "Other"


def test_features_and_segments():
    df = pd.DataFrame({
        "release_id": [1, 2, 3, 4], "copies": [1, 2, 1, 1], "keep": [0, 0, 1, 0],
        "first_added": ["2009-08-20"] * 4, "genres": ["Electronic, Rock", None, "Electronic", "Electronic"],
        "styles": ["Techno, Minimal", None, "House", "House"], "released_year": [1999, np.nan, 2004, 2001],
        "format": ['12"', "LP", '12"', '12"'],
        "community_have": [100, 100, 100, 100], "community_want": [300, 10, 300, 10],
        "num_for_sale": [3, 0, 3, 3], "lowest_price": [20.0, np.nan, 20.0, 2.0]})
    out = add_features(df, price_hi=15, demand_hi=10)
    assert out.loc[0, "sell_segment"] == "High value, high demand"
    assert out.loc[2, "sell_segment"] == "Keep (not for sale)"
    assert out.loc[1, "sell_segment"] == "No price"
    assert out.loc[3, "sell_segment"] == "Low value, low demand"
    assert out.loc[0, "floor_value"] == 20.0 and out.loc[0, "primary_style"] == "Techno"
    assert out["sell_candidate"].tolist() == [True, False, False, True]    # kept and unpriced are excluded


def test_spare_copy_of_kept_release_stays_sellable():
    df = pd.DataFrame({"release_id": [1], "copies": [2], "copies_sellable": [1], "keep": [0], "first_added": ["2023-01-01"],
                       "genres": ["Electronic"], "styles": ["Techno"], "released_year": [2016], "format": ['12"'],
                       "community_have": [100], "community_want": [300], "num_for_sale": [3], "lowest_price": [20.0]})
    out = add_features(df)
    assert out.loc[0, "sell_candidate"] and out.loc[0, "sellable_value"] == 20.0 and out.loc[0, "floor_value"] == 40.0
