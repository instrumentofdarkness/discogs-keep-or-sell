from datetime import datetime

import pytest
from sqlalchemy import create_engine, text

from src.db import init_db
from src.sales_history import load_folder, load_page, parse_sales_history

# Minimal synthetic page with the same structure as a Discogs "Sales History" page (not real Discogs content).
ROW = ('<tr class="odd sales-history-row float_fix"><td class="has_header"> {d} </td>'
       '<td> {m} </td><td> {s} </td><td class="price"> {p} </td><td class="converted_price"> {o} </td></tr>')


def page(rows, rid=123456):
    body = "".join(ROW.format(d=d, m=m, s=s, p=p, o=o) for d, m, s, p, o in rows)
    return (f'<a href="https://www.discogs.com/sell/history/{rid}">x</a>'
            f'<table class="sales-history-table"><tbody>{body}</tbody></table>')


ROWS = [("2026-12-02", "Very Good Plus (VG+)", "Very Good Plus (VG+)", "€16.50", "€16.50"),
        ("2026-10-01", "Mint (M)", "Mint (M)", "€1,011.47", "¥2,000"),
        ("2025-03-18", "Near Mint (NM or M-)", "Generic", "€8.64", "$9.39")]


@pytest.fixture
def engine(tmp_path):
    e = create_engine(f"sqlite:///{tmp_path/'t.sqlite'}", future=True)
    init_db(e)
    return e


def test_parse_rows_prices_and_release_id():
    df = parse_sales_history(page(ROWS))
    assert df.release_id.unique().tolist() == [123456]
    assert df.price.tolist() == [16.5, 1011.47, 8.64]
    assert set(df.currency) == {"EUR"}
    assert df.order_date.iloc[0] == datetime(2026, 12, 2)
    assert df.sleeve_condition.iloc[2] == "Generic"


def test_release_id_falls_back_to_file_name():
    html = page(ROWS).replace("sell/history/123456", "somewhere")
    assert parse_sales_history(html, "history_987654.htm").release_id.iloc[0] == 987654


def test_load_is_idempotent_and_newer_page_replaces(engine, tmp_path):
    p = tmp_path / "a.htm"
    p.write_text(page(ROWS))
    assert load_page(engine, p)["status"] == "loaded"
    assert load_page(engine, p)["status"].startswith("skipped")
    p2 = tmp_path / "b.htm"
    p2.write_text(page([("2026-12-20", "Mint (M)", "Mint (M)", "€20.00", "€20.00")] + ROWS))
    assert load_page(engine, p2)["n_sales"] == 4
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM sales_history")).scalar() == 4


def test_load_folder_ignores_other_files(engine, tmp_path):
    (tmp_path / "a.htm").write_text(page(ROWS))
    (tmp_path / "notes.txt").write_text("hi")
    assert len(load_folder(engine, tmp_path)) == 1
