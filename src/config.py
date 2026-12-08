"""Settings come from environment variables (loaded from .env). Nothing secret lives in code."""
from __future__ import annotations

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

load_dotenv()


def get_engine(url: str | None = None) -> Engine:
    url = url or os.getenv("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return create_engine(url, future=True)


def discogs_settings() -> dict:
    token = os.getenv("DISCOGS_TOKEN")
    if not token:
        raise SystemExit("DISCOGS_TOKEN is not set. Add it to your .env file.")
    return {
        "token": token,
        "username": os.getenv("DISCOGS_USERNAME", ""),
        "currency": os.getenv("DISCOGS_CURRENCY", "EUR"),
        "user_agent": os.getenv("DISCOGS_USER_AGENT", "KeepOrSell/0.1"),
    }
