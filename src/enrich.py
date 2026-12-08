"""Enrich the current collection with Discogs API data, with a cache so reruns only fetch what's new.

  python -m src.enrich --limit 5          # try it on 5 releases first
  python -m src.enrich                    # everything not fetched yet (~1 s per release)
  python -m src.enrich --max-age-days 7   # also refresh rows older than 7 days
Safe to interrupt: every release is committed as soon as it is fetched.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta

import requests
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .db import init_db
from .discogs_client import DiscogsClient, NotFound, parse_release


def releases_to_fetch(engine: Engine, max_age_days: int | None) -> list[int]:
    cutoff = datetime.now() - timedelta(days=max_age_days) if max_age_days is not None else None
    sql = ("SELECT DISTINCT c.release_id, e.fetched_at, e.fetch_status FROM v_current_items c "
           "LEFT JOIN release_enrichment e ON e.release_id = c.release_id ORDER BY c.release_id")
    todo = []
    with engine.connect() as conn:
        for rid, fetched_at, status in conn.execute(text(sql)):
            if fetched_at is None or status == "error":
                todo.append(rid)
            elif cutoff is not None and fetched_at < cutoff and status != "not_found":
                todo.append(rid)
    return todo


def save(engine: Engine, release_id: int, status: str, fields: dict | None = None, currency: str | None = None) -> None:
    row = {"release_id": release_id, "fetched_at": datetime.now(), "fetch_status": status,
           "genres": None, "styles": None, "community_have": None, "community_want": None,
           "rating_avg": None, "num_for_sale": None, "lowest_price": None, "currency": currency}
    row.update(fields or {})
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM release_enrichment WHERE release_id=:release_id"), row)
        conn.execute(text(
            "INSERT INTO release_enrichment (release_id, fetched_at, fetch_status, genres, styles, community_have, "
            "community_want, rating_avg, num_for_sale, lowest_price, currency) VALUES (:release_id, :fetched_at, "
            ":fetch_status, :genres, :styles, :community_have, :community_want, :rating_avg, :num_for_sale, "
            ":lowest_price, :currency)"), row)


def enrich(engine: Engine, client, limit: int | None = None, max_age_days: int | None = None) -> dict:
    init_db(engine)
    todo = releases_to_fetch(engine, max_age_days)
    if limit:
        todo = todo[:limit]
    counts = {"ok": 0, "not_found": 0, "error": 0}
    for i, rid in enumerate(todo, 1):
        try:
            save(engine, rid, "ok", parse_release(client.get_release(rid), client.currency), client.currency)
            counts["ok"] += 1
        except NotFound:
            save(engine, rid, "not_found", currency=client.currency)
            counts["not_found"] += 1
        except (requests.RequestException, RuntimeError) as exc:
            save(engine, rid, "error", currency=client.currency)
            counts["error"] += 1
            print(f"  release {rid}: {exc}")
        if i % 25 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)} fetched {counts}")
    print(f"Enrichment done: {counts} (releases skipped because already cached: not counted)")
    return counts


if __name__ == "__main__":
    from .config import discogs_settings, get_engine
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--max-age-days", type=int)
    a = ap.parse_args()
    s = discogs_settings()
    enrich(get_engine(), DiscogsClient(s["token"], s["user_agent"], s["currency"]), a.limit, a.max_age_days)
