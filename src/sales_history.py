"""Sales history: parse hand-saved Discogs "Sales History" pages and store them in MySQL.

Why manual: the Discogs API has no sales-history endpoint, and automated requests to the website may
break its terms of service. So the ACQUISITION is manual (File > Save Page As > "Webpage, HTML only"
on https://www.discogs.com/sell/history/<release_id>), and everything after that is automated:
parse -> validate -> load (idempotent) -> analyse in the notebook.

Raw pages live in data/raw/sales_history/ (git-ignored). Seller comments are deliberately not stored.

CLI:  python -m src.sales_history data/raw/sales_history
"""
from __future__ import annotations

import hashlib
import html as htmllib
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

COLUMNS = ["release_id", "sale_no", "order_date", "media_condition", "sleeve_condition",
           "price", "currency"]
_CURRENCY = {"€": "EUR", "$": "USD", "£": "GBP", "¥": "JPY"}
_ROW = re.compile(r'<tr class="[^"]*sales-history-row[^"]*">(.*?)</tr>', re.S)
_CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)


def _clean(fragment: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def _price(txt: str) -> tuple[float | None, str | None]:
    """'€1,234.50' -> (1234.5, 'EUR'). Unknown format -> (None, None)."""
    m = re.match(r"^\s*([^\d\s-]+)\s*([\d.,]+)\s*$", txt)
    if not m:
        return None, None
    symbol, number = m.groups()
    return float(number.replace(",", "")), _CURRENCY.get(symbol, symbol)


def release_id_from(html: str, filename: str = "") -> int | None:
    """The release id is in the page's own links (.../sell/history/<id>); fall back to the file name."""
    m = re.search(r"sell/history/(\d+)", html)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d{3,})", Path(filename).name)
    return int(m.group(1)) if m else None


def parse_sales_history(html: str, filename: str = "") -> pd.DataFrame:
    """One row per sale, newest first, exactly as listed on the page."""
    rid = release_id_from(html, filename)
    if rid is None:
        raise ValueError(f"{filename or 'page'}: cannot find the release id")
    rows = []
    for n, row in enumerate(_ROW.findall(html)):
        cells = [_clean(c) for c in _CELL.findall(row)]
        if len(cells) < 4:
            continue
        price, currency = _price(cells[3])
        rows.append({"release_id": rid, "sale_no": n, "order_date": datetime.strptime(cells[0], "%Y-%m-%d"),
                     "media_condition": cells[1] or None, "sleeve_condition": cells[2] or None,
                     "price": price, "currency": currency})
    return pd.DataFrame(rows, columns=COLUMNS)


def load_page(engine: Engine, path: str | Path) -> dict:
    """Load one saved page. Same page again -> skipped; newer page of the same release -> replaces it."""
    path = Path(path)
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    df = parse_sales_history(raw.decode("utf-8", errors="replace"), path.name)
    if df.empty:
        return {"file": path.name, "status": "no sales found"}
    rid = int(df.release_id.iloc[0])
    with engine.begin() as conn:
        same = conn.execute(text("SELECT 1 FROM sales_history WHERE release_id=:r AND source_sha256=:s LIMIT 1"),
                            {"r": rid, "s": sha}).scalar()
        if same:
            return {"file": path.name, "release_id": rid, "status": "skipped (already loaded)"}
        conn.execute(text("DELETE FROM sales_history WHERE release_id=:r"), {"r": rid})
        df = df.assign(source_file=path.name, source_sha256=sha, loaded_at=datetime.now(timezone.utc).replace(tzinfo=None))
        df.to_sql("sales_history", conn, if_exists="append", index=False)
    return {"file": path.name, "release_id": rid, "status": "loaded", "n_sales": len(df)}


def load_folder(engine: Engine, folder: str | Path) -> list[dict]:
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in {".htm", ".html"})
    return [load_page(engine, p) for p in files]


if __name__ == "__main__":
    from .config import get_engine
    from .db import init_db

    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.sales_history <folder with saved pages>")
    eng = get_engine()
    init_db(eng)
    for res in load_folder(eng, sys.argv[1]):
        print(res)
