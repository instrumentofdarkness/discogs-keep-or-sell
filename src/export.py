"""Export the dashboard-ready tables as CSV for Tableau Public (web authoring reads files, not MySQL).

  python -m src.export        ->  exports/dashboard_releases.csv, exports/snapshot_changes.csv, exports/sales_history.csv
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from .db import init_db

OUT = Path(__file__).resolve().parent.parent / "exports"


def export(engine: Engine, out_dir: Path = OUT) -> list[Path]:
    init_db(engine)
    out_dir.mkdir(exist_ok=True)
    files = []
    for name, sql in {
        "dashboard_releases": "SELECT * FROM v_release_dashboard ORDER BY artist, title",
        "snapshot_changes": "SELECT s.taken_at, c.* FROM snapshot_changes c JOIN snapshots s USING (snapshot_id)",
        # sale rows only (no seller comments are ever stored); used by notebook 02 when MySQL is not available
        "sales_history": "SELECT release_id, sale_no, order_date, media_condition, sleeve_condition, price, currency "
                         "FROM sales_history ORDER BY release_id, sale_no",
    }.items():
        path = out_dir / f"{name}.csv"
        pd.read_sql(sql, engine).to_csv(path, index=False)
        files.append(path)
        print(f"wrote {path}")
    return files


if __name__ == "__main__":
    from .config import get_engine
    export(get_engine())
