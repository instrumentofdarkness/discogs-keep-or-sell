"""Load a Discogs collection export (CSV) as a new snapshot and record what changed.

Usage:  python -m src.load_snapshot data/raw/DJ_Snob-collection-20261208-1336.csv
Safe to run again: a file that was already loaded (same content) is skipped.
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from .db import init_db

# Discogs export column -> our column
COLUMN_MAP = {
    "Catalog#": "catalog_no",
    "Artist": "artist",
    "Title": "title",
    "Label": "label",
    "Format": "format",
    "Released": "released_year",
    "release_id": "release_id",
    "CollectionFolder": "folder",
    "Date Added": "date_added",
    "Collection Media Condition": "media_condition",
    "Collection Sleeve Condition": "sleeve_condition",
    "Collection Notes": "notes",
}
RELEASE_COLS = ["release_id", "catalog_no", "artist", "title", "label", "format", "released_year"]
ITEM_COLS = ["release_id", "copy_no", "date_added", "folder", "media_condition", "sleeve_condition", "notes",
             "keep_field", "keep_marked"]
COMPARE_COLS = ["folder", "media_condition", "sleeve_condition", "notes", "keep_field"]


NO_VALUES = {"", "no", "n", "false", "0", "-", "nan", "none"}


def find_keep_column(raw: pd.DataFrame, configured: str | None) -> str | None:
    """Custom Discogs fields show up as extra export columns; take the one with 'keep' in its name."""
    extra = [c for c in raw.columns if c not in COLUMN_MAP]
    if configured:
        return configured if configured in raw.columns else None
    return next((c for c in extra if "keep" in c.lower()), None)


def read_export(path: str | Path, keep_folders: list[str] | None = None,
                keep_column: str | None = None) -> pd.DataFrame:
    """Read + clean a Discogs export. The export has no instance id, so owned copies of the same
    release are numbered 1, 2, ... in order of Date Added.
    A record counts as 'keep' if it sits in a keep folder (default: "Keep") or its keep field is filled."""
    from .config import keep_settings
    cfg = keep_settings()
    keep_folders = cfg["folders"] if keep_folders is None else [f.lower() for f in keep_folders]
    raw = pd.read_csv(path)
    keep_col = find_keep_column(raw, keep_column or cfg["column"])
    missing = [c for c in COLUMN_MAP if c not in raw.columns]
    if missing:
        raise ValueError(f"Export is missing expected columns: {missing}")
    df = raw[list(COLUMN_MAP)].rename(columns=COLUMN_MAP)
    df["keep_field"] = raw[keep_col].astype("string").str.strip() if keep_col else pd.Series(pd.NA, index=raw.index, dtype="string")
    df["keep_field"] = df["keep_field"].astype(object).where(df["keep_field"].notna(), None)
    in_folder = df["folder"].astype("string").str.lower().isin(keep_folders)
    field_set = df["keep_field"].map(lambda v: v is not None and str(v).strip().lower() not in NO_VALUES)
    df["keep_marked"] = (in_folder | field_set).astype(int)
    df.attrs["keep_column"], df.attrs["keep_folders"] = keep_col, keep_folders
    df["date_added"] = pd.to_datetime(df["date_added"], errors="coerce")
    df["released_year"] = df["released_year"].replace(0, pd.NA).astype("Int64")  # 0 = unknown on Discogs
    df = df.sort_values(["release_id", "date_added"], kind="stable").reset_index(drop=True)
    df["copy_no"] = df.groupby("release_id").cumcount() + 1
    return df


def file_sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def diff_snapshots(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Row per change between two snapshots (each: release_id, copy_no + COMPARE_COLS)."""
    cols = ["release_id", "copy_no"] + COMPARE_COLS
    m = old[cols].merge(new[cols], on=["release_id", "copy_no"], how="outer",
                        suffixes=("_old", "_new"), indicator="side")
    old_ids, new_ids = set(old["release_id"]), set(new["release_id"])
    out = []
    for r in m.itertuples(index=False):
        rid = int(r.release_id)
        if r.side == "right_only":
            out.append((rid, "added" if rid not in old_ids else "copy_added", f"copy {r.copy_no}"))
        elif r.side == "left_only":
            out.append((rid, "removed" if rid not in new_ids else "copy_removed", f"copy {r.copy_no}"))
        else:
            diffs = []
            for c in COMPARE_COLS:
                a, b = getattr(r, f"{c}_old"), getattr(r, f"{c}_new")
                if not (pd.isna(a) and pd.isna(b)) and a != b:
                    diffs.append(f"{c}: {None if pd.isna(a) else a} -> {None if pd.isna(b) else b}")
            if diffs:
                out.append((rid, "changed", f"copy {r.copy_no}; " + "; ".join(diffs)))
    return pd.DataFrame(out, columns=["release_id", "change_type", "detail"])


def _upsert_releases(conn: Connection, df: pd.DataFrame) -> None:
    rel = df[RELEASE_COLS].drop_duplicates("release_id")
    existing = {r[0] for r in conn.execute(text("SELECT release_id FROM releases"))}
    new_rows = rel[~rel["release_id"].isin(existing)]
    if len(new_rows):
        new_rows.to_sql("releases", conn, if_exists="append", index=False)
    old_rows = rel[rel["release_id"].isin(existing)]
    if len(old_rows):
        recs = [{k: (None if pd.isna(v) else v) for k, v in r.items()} for r in old_rows.to_dict("records")]
        conn.execute(text(
            "UPDATE releases SET catalog_no=:catalog_no, artist=:artist, title=:title, label=:label, "
            "format=:format, released_year=:released_year WHERE release_id=:release_id"), recs)


def load_snapshot(engine: Engine, path: str | Path) -> dict | None:
    init_db(engine)
    path = Path(path)
    sha = file_sha256(path)
    df = read_export(path)
    with engine.begin() as conn:
        dup = conn.execute(text("SELECT snapshot_id FROM snapshots WHERE sha256=:s"), {"s": sha}).scalar()
        if dup is not None:
            print(f"{path.name} was already loaded as snapshot {dup} - nothing to do.")
            return None
        prev_id = conn.execute(text("SELECT MAX(snapshot_id) FROM snapshots")).scalar()
        conn.execute(text("INSERT INTO snapshots (taken_at, source, source_file, sha256, n_items) "
                          "VALUES (:t, 'csv', :f, :s, :n)"),
                     {"t": datetime.now(), "f": path.name, "s": sha, "n": len(df)})
        snap_id = conn.execute(text("SELECT snapshot_id FROM snapshots WHERE sha256=:s"), {"s": sha}).scalar()

        _upsert_releases(conn, df)
        items = df[ITEM_COLS].copy()
        items.insert(0, "snapshot_id", snap_id)
        items.to_sql("snapshot_items", conn, if_exists="append", index=False)

        changes = pd.DataFrame(columns=["release_id", "change_type", "detail"])
        if prev_id is not None:
            old = pd.read_sql(text("SELECT release_id, copy_no, folder, media_condition, sleeve_condition, notes, keep_field "
                                   "FROM snapshot_items WHERE snapshot_id=:p"), conn, params={"p": prev_id})
            changes = diff_snapshots(old, df)
            if len(changes):
                changes.insert(0, "snapshot_id", snap_id)
                changes.to_sql("snapshot_changes", conn, if_exists="append", index=False)

    print(f"Keep markers: folder in {df.attrs['keep_folders']}, field column "
          f"{df.attrs['keep_column']!r} -> {int(df['keep_marked'].sum())} item(s) marked keep")
    summary = {"snapshot_id": snap_id, "items": len(df), "releases": df["release_id"].nunique(),
               "changes": changes["change_type"].value_counts().to_dict() if len(changes) else {}}
    print(f"Loaded snapshot {snap_id}: {summary['items']} items, {summary['releases']} releases; "
          f"changes vs previous: {summary['changes'] or ('n/a (first snapshot)' if prev_id is None else 'none')}")
    return summary


if __name__ == "__main__":
    from .config import get_engine
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv_path")
    load_snapshot(get_engine(), ap.parse_args().csv_path)
