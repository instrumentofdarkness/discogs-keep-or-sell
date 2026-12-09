import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from src.enrich import enrich
from src.discogs_client import NotFound, parse_release
from src.keep import set_keep
from src.load_snapshot import load_snapshot, read_export

COLS = ["Catalog#", "Artist", "Title", "Label", "Format", "Rating", "Released", "release_id",
        "CollectionFolder", "Date Added", "Collection Media Condition", "Collection Sleeve Condition",
        "Collection Notes"]


def write_csv(path, rows):
    pd.DataFrame(rows, columns=COLS).to_csv(path, index=False)
    return path


def row(rid, artist="A", folder="Uncategorized", media=None, year=2000, added="2009-08-20 07:00:00", notes=None):
    return ["X1", artist, f"T{rid}", "L", '12"', None, year, rid, folder, added, media, None, notes]


@pytest.fixture
def engine(tmp_path):
    return create_engine(f"sqlite:///{tmp_path/'t.sqlite'}", future=True)


def q(engine, sql):
    with engine.connect() as c:
        return [tuple(r) for r in c.execute(text(sql))]


def test_duplicates_get_copy_numbers_and_year_zero_is_null(tmp_path):
    p = write_csv(tmp_path / "a.csv", [row(1, added="2023-01-01 10:00:00"), row(1, added="2026-01-01 10:00:00"), row(2, year=0)])
    df = read_export(p)
    assert df[df.release_id == 1].copy_no.tolist() == [1, 2]
    assert pd.isna(df[df.release_id == 2].released_year.iloc[0])


def test_first_load_idempotent_then_diff(engine, tmp_path):
    s1 = write_csv(tmp_path / "s1.csv", [row(1), row(2), row(3)])
    assert load_snapshot(engine, s1)["changes"] == {}
    assert load_snapshot(engine, s1) is None                      # same file again: skipped
    assert q(engine, "SELECT COUNT(*) FROM snapshots") == [(1,)]
    s2 = write_csv(tmp_path / "s2.csv", [row(1, media="Near Mint (NM or M-)"), row(3), row(3, added="2026-12-01 10:00:00"), row(4)])
    res = load_snapshot(engine, s2)
    assert res["changes"] == {"added": 1, "removed": 1, "copy_added": 1, "changed": 1}
    assert q(engine, "SELECT COUNT(*) FROM v_current_items") == [(4,)]   # current = newest snapshot only
    assert q(engine, "SELECT COUNT(*) FROM releases") == [(4,)]


def test_keep_flag_and_keep_folder_survive_new_snapshot(engine, tmp_path):
    load_snapshot(engine, write_csv(tmp_path / "s1.csv", [row(1), row(2), row(3, folder="Keep")]))
    set_keep(engine, 1, True, "first record")
    load_snapshot(engine, write_csv(tmp_path / "s2.csv", [row(1), row(2), row(3, folder="Keep"), row(5)]))
    assert q(engine, "SELECT release_id, keep FROM v_release_dashboard ORDER BY release_id") == [(1, 1), (2, 0), (3, 1), (5, 0)]
    set_keep(engine, 1, False)
    assert q(engine, "SELECT keep FROM v_release_dashboard WHERE release_id=1") == [(0,)]


class FakeClient:
    currency = "EUR"
    def get_release(self, rid):
        if rid == 2:
            raise NotFound("x")
        return {"genres": ["Electronic"], "styles": ["Techno", "Minimal"], "community": {"have": 100, "want": 40,
                "rating": {"average": 4.2}}, "lowest_price": 9.5, "num_for_sale": 7}


def test_enrichment_caches(engine, tmp_path):
    load_snapshot(engine, write_csv(tmp_path / "s1.csv", [row(1), row(2)]))
    assert enrich(engine, FakeClient()) == {"ok": 1, "not_found": 1, "error": 0}
    assert enrich(engine, FakeClient()) == {"ok": 0, "not_found": 0, "error": 0}   # nothing left to fetch
    r = q(engine, "SELECT genres, styles, community_want, lowest_price, num_for_sale FROM v_release_dashboard WHERE release_id=1")
    assert r == [("Electronic", "Techno, Minimal", 40, 9.5, 7)]


def test_parse_release_handles_missing_fields():
    out = parse_release({}, "EUR")
    assert out["genres"] is None and out["lowest_price"] is None


def test_keep_field_column_is_detected_and_folder_default(engine, tmp_path):
    df = pd.DataFrame([row(1), row(2), row(3), row(4, folder="Keep")], columns=COLS)
    df["Collection Keep"] = [None, "yes", "no", None]
    p = tmp_path / "k.csv"; df.to_csv(p, index=False)
    out = read_export(p, keep_folders=["Keep"])
    assert out.sort_values("release_id").keep_marked.tolist() == [0, 1, 0, 1]
    load_snapshot(engine, p)
    assert q(engine, "SELECT release_id, keep FROM v_release_dashboard ORDER BY release_id") == [(1, 0), (2, 1), (3, 0), (4, 1)]


def test_existing_database_gets_new_columns(engine, tmp_path):
    with engine.begin() as c:   # simulate the first version of the table, without keep columns
        c.execute(text("CREATE TABLE snapshot_items (snapshot_id INTEGER, release_id INTEGER, copy_no INTEGER, "
                       "date_added DATETIME, folder VARCHAR(100), media_condition VARCHAR(50), "
                       "sleeve_condition VARCHAR(50), notes TEXT, PRIMARY KEY (snapshot_id, release_id, copy_no))"))
    load_snapshot(engine, write_csv(tmp_path / "s.csv", [row(1, folder="Keep")]))
    assert q(engine, "SELECT keep FROM v_release_dashboard") == [(1,)]


def test_kept_copy_of_a_duplicate_leaves_the_spare_sellable(engine, tmp_path):
    load_snapshot(engine, write_csv(tmp_path / "s1.csv", [
        row(7, folder="Keep", added="2026-12-04 09:00:00"), row(7, added="2023-08-25 04:00:00"), row(8, folder="Keep")]))
    assert q(engine, "SELECT release_id, copies, copies_kept, copies_sellable, keep FROM v_release_dashboard ORDER BY 1") == [
        (7, 2, 1, 1, 0), (8, 1, 1, 0, 1)]
