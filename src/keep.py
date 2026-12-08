"""OPTIONAL fallback. The normal way to mark a keeper is in Discogs itself (folder "Keep" or a
"keep" custom field) - the loader reads that from each export. Use this only for overrides.

  python -m src.keep add 299415 "first record I ever bought"
  python -m src.keep remove 299415
  python -m src.keep list
(Alternative: move the record into a Discogs folder called "Keep" - the views pick that up too.)
"""
from __future__ import annotations

import argparse
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .db import init_db


def set_keep(engine: Engine, release_id: int, keep: bool, reason: str | None = None) -> None:
    init_db(engine)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM keep_flags WHERE release_id=:r"), {"r": release_id})
        if not keep:            # "remove" = delete the flag
            return
        conn.execute(text("INSERT INTO keep_flags (release_id, keep, reason, updated_at) VALUES (:r,:k,:why,:t)"),
                     {"r": release_id, "k": keep, "why": reason, "t": datetime.now()})


if __name__ == "__main__":
    from .config import get_engine
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["add", "remove", "list"])
    ap.add_argument("release_id", type=int, nargs="?")
    ap.add_argument("reason", nargs="?")
    a = ap.parse_args()
    eng = get_engine()
    if a.action == "list":
        init_db(eng)
        with eng.connect() as c:
            for row in c.execute(text("SELECT release_id, keep, reason FROM keep_flags ORDER BY release_id")):
                print(tuple(row))
    else:
        if a.release_id is None:
            ap.error("release_id required")
        set_keep(eng, a.release_id, a.action == "add", a.reason)
