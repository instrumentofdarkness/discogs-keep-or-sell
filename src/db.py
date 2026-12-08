"""Schema (portable SQLAlchemy definitions) + SQL views.

Design: every uploaded collection file is stored as an immutable SNAPSHOT.
The "current" collection is simply the newest snapshot, so re-uploading an updated export never
overwrites history, and the difference between two snapshots is the audit trail.
"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, MetaData, String, Table, Text, text,
)
from sqlalchemy.engine import Engine

metadata = MetaData()

snapshots = Table(
    "snapshots", metadata,
    Column("snapshot_id", Integer, primary_key=True, autoincrement=True),
    Column("taken_at", DateTime, nullable=False),
    Column("source", String(10), nullable=False),          # 'csv' (later also 'api')
    Column("source_file", String(255)),
    Column("sha256", String(64), unique=True),              # same file twice -> skipped
    Column("n_items", Integer),
)

releases = Table(                                           # one row per Discogs release
    "releases", metadata,
    Column("release_id", Integer, primary_key=True, autoincrement=False),
    Column("catalog_no", String(100)),
    Column("artist", String(255)),
    Column("title", String(500)),
    Column("label", String(255)),
    Column("format", String(255)),
    Column("released_year", Integer),
)

snapshot_items = Table(                                     # one row per owned copy per snapshot
    "snapshot_items", metadata,
    Column("snapshot_id", Integer, ForeignKey("snapshots.snapshot_id"), primary_key=True),
    Column("release_id", Integer, ForeignKey("releases.release_id"), primary_key=True),
    Column("copy_no", Integer, primary_key=True),
    Column("date_added", DateTime),
    Column("folder", String(100)),
    Column("media_condition", String(50)),
    Column("sleeve_condition", String(50)),
    Column("notes", Text),
)

snapshot_changes = Table(                                   # diff vs previous snapshot
    "snapshot_changes", metadata,
    Column("change_id", Integer, primary_key=True, autoincrement=True),
    Column("snapshot_id", Integer, ForeignKey("snapshots.snapshot_id"), nullable=False),
    Column("release_id", Integer, nullable=False),
    Column("change_type", String(20), nullable=False),      # added/removed/copy_added/copy_removed/changed
    Column("detail", Text),
)

release_enrichment = Table(                                 # API cache, one row per release
    "release_enrichment", metadata,
    Column("release_id", Integer, primary_key=True, autoincrement=False),
    Column("fetched_at", DateTime, nullable=False),
    Column("fetch_status", String(20), nullable=False),     # ok / not_found / error
    Column("genres", String(255)),
    Column("styles", String(500)),
    Column("community_have", Integer),
    Column("community_want", Integer),
    Column("rating_avg", Float),
    Column("num_for_sale", Integer),
    Column("lowest_price", Float),
    Column("currency", String(10)),
)

keep_flags = Table(                                         # the human factor: survives every new snapshot
    "keep_flags", metadata,
    Column("release_id", Integer, primary_key=True, autoincrement=False),
    Column("keep", Boolean, nullable=False),
    Column("reason", String(255)),
    Column("updated_at", DateTime),
)


def init_db(engine: Engine) -> None:
    metadata.create_all(engine)
    views_sql = (Path(__file__).resolve().parent.parent / "sql" / "views.sql").read_text()
    with engine.begin() as conn:
        for stmt in views_sql.split(";"):
            if stmt.strip():
                conn.execute(text(stmt))
