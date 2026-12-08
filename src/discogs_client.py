"""Small Discogs API client: authenticated, rate-limited (60 requests/min), retries on HTTP 429."""
from __future__ import annotations

import time

import requests

BASE = "https://api.discogs.com"


class NotFound(Exception):
    pass


class DiscogsClient:
    def __init__(self, token: str, user_agent: str, currency: str = "EUR", min_interval: float = 1.1):
        self.currency = currency
        self.min_interval = min_interval          # 1.1 s  ->  ~55 requests/min, under the 60/min limit
        self._last = 0.0
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Authorization": f"Discogs token={token}"})

    def _get(self, path: str, params: dict | None = None, retries: int = 4) -> dict:
        for attempt in range(retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            resp = self.session.get(f"{BASE}{path}", params=params, timeout=30)
            if resp.status_code == 429:           # rate limited: back off and retry
                time.sleep(float(resp.headers.get("Retry-After", 15)) + attempt * 5)
                continue
            if resp.status_code == 404:
                raise NotFound(path)
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError(f"Still rate limited after {retries} retries: {path}")

    def get_release(self, release_id: int) -> dict:
        """Release details incl. genres/styles, community have/want and marketplace price/supply."""
        return self._get(f"/releases/{release_id}", {"curr_abbr": self.currency})


def parse_release(data: dict, currency: str) -> dict:
    """Pick the fields we analyse out of a /releases/{id} response."""
    community = data.get("community") or {}
    return {
        "genres": ", ".join(data.get("genres") or []) or None,
        "styles": ", ".join(data.get("styles") or []) or None,
        "community_have": community.get("have"),
        "community_want": community.get("want"),
        "rating_avg": (community.get("rating") or {}).get("average"),
        "num_for_sale": data.get("num_for_sale"),
        "lowest_price": data.get("lowest_price"),
        "currency": currency,
    }
