# Keep or sell? Valuing a DJ record collection

**What is my DJ record collection worth, and which records are worth selling - while respecting the ones that are too precious to sell, whatever the numbers say?**

I have been collecting records since the mid-1990s. This project turns my Discogs collection into a decision tool: a data pipeline pulls market data for every release, an analysis explains what drives price, and an interactive dashboard shows a sell shortlist that leaves out the records I have marked as keepers.

**[Interactive dashboard on Tableau Public] https://public.tableau.com/app/profile/jakub.jakub5789/viz/discogs-keep-or-sell/Dashboard1**

![Dashboard](docs/dashboard.png)

*Final project of the Data Analytics bootcamp at WBS Coding School, December 2026.*

---

## Key findings
*(Snapshot of 9 December 2026: 678 releases, 679 copies. The numbers move as I keep auditing the physical collection.)*

- **Value is concentrated.** The cheapest current asking prices add up to about EUR 8,400 for the whole collection, but the typical record is cheap (median EUR 7). The top 10% of records make up about 40% of the value; the cheapest half only about 14%.
- **Demand explains price best.** Price follows how many people want a record per copy for sale (Spearman correlation 0.82), much more than the number of owners (0.25) or the release year (0.14). Style, era and format matter too: Electro and Drum n Bass are priced higher than House, LPs higher than 12" singles, and 2010s releases higher than 1990s.
- **A first sell logic with four segments** (price x demand): 106 records are high value and high demand (about half of the sellable value, EUR 3,836); 49 are high value but low demand (the asking price may not be reachable); 44 are in demand but cheap; 426 are cheap and low demand.
- **Keepers are taken out first.** 47 releases are marked keep (about EUR 710 of asking prices); the remaining 625 records for sale are worth about EUR 7,666 at today's lowest asking prices.

> **Important:** value here is the *lowest asking price* on Discogs in any condition. It is not a sale price, so all numbers are a rough upper bound, not a valuation.

## How it works

```
Discogs collection export (CSV)      Discogs API (per release)
        |                                    |
  src/load_snapshot.py                  src/enrich.py   (cached, 60 requests/min limit)
        |                                    |
        +---------------> MySQL <------------+
                  snapshots - releases - snapshot_items - snapshot_changes
                  release_enrichment - keep_flags   (+ views in sql/views.sql)
                              |
                notebooks/01_cleaning_eda.ipynb  (analysis, segments)
                              |
              exports/dashboard_analysis.csv -> Tableau Public dashboard
```

**Design decisions**
- **Snapshots instead of overwriting.** My collection changes while I audit the physical records, so every export is stored as an immutable snapshot. The newest snapshot is the current collection, and the differences between snapshots (added, removed, changed) are logged. Loading the same file twice is skipped.
- **API data is cached per release,** so a new snapshot only fetches releases that are new, within Discogs' rate limit.
- **"Keep" is decided in Discogs itself** (a folder called `Keep`) and tracked per copy. If I own two copies of a release and keep one, the spare stays on the sell list.
- **Secrets stay out of the repo.** The API token and database password live in a git-ignored `.env`; `.env.example` shows the settings.
- **Tests run without MySQL** (on SQLite) and cover the loader, change tracking, keep handling, API caching and derived features.

## Tech stack
Python (pandas, SQLAlchemy, requests, seaborn, scipy), MySQL, Discogs API, Jupyter, Tableau Public, pytest, GitHub.

## Run it yourself
You need Python 3.9+, a MySQL database, a Discogs account with a collection, and a Discogs personal access token (Settings > Developers).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # fill in DATABASE_URL, DISCOGS_TOKEN, ... (.env is git-ignored)
# in MySQL:  CREATE DATABASE discogs_collection;

python -m src.load_snapshot data/raw/<your-collection-export>.csv   # export your collection from Discogs first
python -m src.enrich --limit 5      # try the API on 5 releases, then run without --limit (~1 s per release)
python -m src.export                # dashboard-ready CSVs in exports/
jupyter notebook notebooks/01_cleaning_eda.ipynb   # analysis; also writes exports/dashboard_analysis.csv
pytest                              # tests
```

Upload `exports/dashboard_analysis.csv` to Tableau Public. The step-by-step dashboard build is in [`docs/tableau-dashboard.md`](docs/tableau-dashboard.md).

## Project structure
```
src/            pipeline: config, db schema, snapshot loader, API client, enrichment, export, features
sql/views.sql   views for the current collection and the dashboard table
notebooks/      01_cleaning_eda.ipynb - data quality, value distribution, price drivers, segments
docs/           dashboard build guide
tests/          pytest tests
exports/        generated CSVs for Tableau (not committed)
data/raw/       your Discogs exports (not committed)
```

## Data notes and limitations
- Price is the lowest asking price in any condition, not a sale price. Condition (media and sleeve) is only filled in for part of the collection, so no condition-based pricing yet.
- The Discogs export has no copy id: several copies of one release are numbered by *Date Added*.
- `Released = 0` means unknown and is stored as NULL.
- Segments use fixed thresholds (asking price of EUR 15 or more = high value; top quarter of want per copy for sale = high demand). They are a first draft, not a model.
- Only the first-listed style of a release is used for style comparisons.
- Purchase prices are unknown and out of scope.

## Next steps
- Add sale history (what records actually sold for) to calibrate the asking prices.
- Condition-aware prices once the audit has filled in the condition fields.
- Pull the collection directly from the Discogs API instead of exporting CSVs.
- Optional: time series forecasting of price trends.

*Optional manual override: `python -m src.keep add <release_id> "reason"` marks a release as keep outside Discogs; the normal way is the Discogs `Keep` folder.*
