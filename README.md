# Keep or sell? Valuing a DJ record collection

What is my DJ record collection worth, and which records are worth selling - while respecting the
ones that are too precious to sell whatever the numbers say?

*(Work in progress: README will be rewritten for recruiters at the end of the project.)*

## Pipeline

```
Discogs collection export (CSV)      Discogs API (per release)
        |                                    |
  src/load_snapshot.py                  src/enrich.py   (cached, 60 req/min limit)
        |                                    |
        +---------------> MySQL <------------+
                  snapshots - releases - snapshot_items - snapshot_changes
                  release_enrichment - keep_flags   (+ views in sql/views.sql)
                              |
                       src/export.py  -> exports/*.csv -> Tableau Public dashboard
```

**The collection changes over time** (physical audit in progress), so every upload is an immutable
*snapshot*. The current collection is the newest snapshot; `snapshot_changes` records what was added,
removed or edited between two snapshots. API data is cached per release, and "keep" decisions live
in their own table, so none of it is lost when a new snapshot arrives.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then fill in DATABASE_URL, DISCOGS_TOKEN, ... (.env is git-ignored)
# in MySQL:  CREATE DATABASE discogs_collection;
```

## Daily use

```bash
python -m src.load_snapshot data/raw/<your-export>.csv   # new/updated export -> new snapshot (+ change log)
python -m src.enrich --limit 5                           # test the API with 5 releases
python -m src.enrich                                     # fetch everything not cached yet (~1 s per release)
python -m src.keep add <release_id> "why"                # mark a record as keep   (or use a Discogs folder "Keep")
python -m src.export                                     # CSVs for Tableau in exports/
pytest                                                   # tests (run on SQLite, no MySQL needed)
```

## Analysis
- `notebooks/01_cleaning_eda.ipynb` - data quality, how value is spread, what drives price (style, era, format,
  supply and demand), a first four-segment sell logic (price x demand), and the export for Tableau.
- `src/features.py` - derived columns shared by the notebook and the dashboard export.
- Value = Discogs **lowest asking price** (an asking-price floor, not a sale price).

## Data notes
- The Discogs export has no instance id: several copies of one release are numbered by *Date Added*.
- `Released = 0` means unknown and is stored as NULL.
- Purchase prices are unknown and out of scope; value = current Discogs market data.
