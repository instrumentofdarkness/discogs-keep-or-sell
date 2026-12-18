# Keep or sell? Valuing a DJ record collection

**What is my DJ record collection worth, and which records are worth selling - while respecting the ones that are too precious to sell, whatever the numbers say?**

I have been collecting records since the mid-1990s. This project turns my Discogs collection into a decision tool: a data pipeline pulls market data for every release, an analysis explains what drives price, and an interactive dashboard shows a sell shortlist that leaves out the records I have marked as keepers. A second, smaller pilot compares the asking prices with what records really sold for, using the Discogs sales history.

**[Collection value and sell list (Tableau Public)](https://public.tableau.com/app/profile/jakub.jakub5789/viz/discogs-keep-or-sell/Dashboard1)**
**[What records really sell for (Tableau Public)](https://public.tableau.com/app/profile/jakub.jakub5789/viz/discogs-sales-history/Whatrecordsreallysellfor)**

![Dashboard](docs/dashboard.png)

*Final project of the Data Analytics bootcamp at WBS Coding School, December 2026.*

---

## Key findings
*(Final data freeze, 18 December 2026: 788 releases, 790 copies.)*

- **Value is concentrated.** The cheapest current asking prices add up to about EUR 10,000 for the whole collection, but the typical record is cheap (median EUR 7). The top 10% of records make up about 39% of the value; the cheapest half only about 15%.
- **Demand explains price best.** Price follows how many people want a record per copy for sale (Spearman correlation 0.79), much more than the number of owners (0.17) or the release year (0.19). High-demand records have a typical asking price of about EUR 22, against EUR 5.50 for the rest. Style, era and format matter too: Electro and Drum n Bass are priced higher than House, LPs higher than 12" singles, and 2010s releases higher than 1990s.
- **A first sell logic with four segments** (price x demand): 79 records are high value and high demand (the sell shortlist, about EUR 2,840 at asking prices); 43 are high value but low demand (the asking price may not be reachable); 35 are in demand but cheap; 347 are cheap and low demand; 4 have no price.
- **Keepers are taken out first.** 280 releases are marked keep (about EUR 3,976 of asking prices); the remaining 504 records for sale are worth about EUR 6,036 at today's lowest asking prices.

> **Important:** value here is the *lowest asking price* on Discogs in any condition. It is not a sale price, so all numbers are a rough upper bound, not a valuation. The pilot below checks how far that holds.

### Pilot: what do records really sell for?
*(Sales history of 30 audited records, 780 sales. The sample is small and not random: mostly records I might sell. Read it as a test of the method, not as a rule for the whole collection.)*

![What records really sell for (dashboard)](docs/dashboard_sales.png)

![Asking floor vs sale price](docs/sales_asking_vs_sold.png)

- **The asking floor is a rough guide, and it errs in both directions.** Of the 30 records, 22 sold at or above the cheapest asking price and 8 below; the median gap is about +26%. For cheap records (floor under EUR 15) the typical sale was about 70-80% above the floor, for expensive in-demand records only about +8%. The biggest misses downwards are slow sellers whose latest sales are old, and two high asks: one record asks EUR 70 but its latest sales have a median of about EUR 12.50.
- **Records differ hugely in how often they sell:** from under one sale a year to about 50 (median about 5). In this sample demand did not predict selling speed (Spearman -0.18, p = 0.35, n = 30): a wanted record can still sell rarely.
- **Condition matters at the low end.** Relative to a record's own typical price, Near Mint, Mint and Very Good Plus all sell at about the typical price (1.07, 1.01, 1.00), Very Good about 28% below (0.72). Good Plus and Good have too few sales (8 and 1) to judge. This is why the audit records the condition of every copy.
- **Price trend (exploratory).** Pooled over the sample, prices are about flat, with a slight tilt up (+2.6% a year since 2022, p about 0.04) and a wide uncertainty band. I treat this as a direction, not a forecast: there is no back-test, no seasonality, and the mix of records changes from quarter to quarter.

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
              exports/dashboard_analysis.csv -> Tableau Public: collection value and sell list

Discogs "Sales History" pages (saved by hand, a sample of records)
        |
  src/sales_history.py  (parse, validate, load; idempotent)
        |
      MySQL: sales_history
        |
  notebooks/02_sales_history.ipynb  (sale vs asking, sales per year, condition, trend)
        |
  exports/dashboard_sales.csv -> Tableau Public: what records really sell for
```

**Design decisions**
- **Snapshots instead of overwriting.** My collection changes while I audit the physical records, so every export is stored as an immutable snapshot. The newest snapshot is the current collection, and the differences between snapshots (added, removed, changed) are logged. Loading the same file twice is skipped.
- **API data is cached per release,** so a new snapshot only fetches releases that are new, within Discogs' rate limit.
- **"Keep" is decided in Discogs itself** (a folder called `Keep`) and tracked per copy. If I own two copies of a release and keep one, the spare stays on the sell list.
- **Sales history is a manual step, and I say so.** Discogs shows the sales history on the website only, not through the API. I save the page of each record by hand (File > Save Page As). Everything after that is automated: the parser reads the saved page, checks it against the page's own statistics, and loads it into MySQL. Saving a page twice is skipped. The raw pages stay out of the repository, and seller comments are never stored.
- **Discogs shows only the last 30 sales.** For busy records those 30 sales cover only a few months. The analysis therefore computes sales per year over the time the shown sales span, and marks the 12-month count as a lower limit when the cap cuts the history inside the last year.
- **Secrets stay out of the repo.** The API token and database password live in a git-ignored `.env`; `.env.example` shows the settings.
- **Tests run without MySQL** (on SQLite) and cover the loader, change tracking, keep handling, API caching and derived features.

## Tech stack
Python (pandas, SQLAlchemy, requests, seaborn, scipy), MySQL, Discogs API, HTML parsing of saved pages, Jupyter, Tableau Public, pytest, GitHub.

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

# optional pilot: sales history
# save the Discogs "Sales History" page of a release (discogs.com/sell/history/<release_id>) into data/raw/sales_history/
python -m src.sales_history data/raw/sales_history
jupyter notebook notebooks/02_sales_history.ipynb  # writes exports/dashboard_sales.csv

pytest                              # tests
```

Upload `exports/dashboard_analysis.csv` (collection value and sell list) and `exports/dashboard_sales.csv` (what records really sell for) to Tableau Public. The step-by-step builds are in [`docs/tableau-dashboard.md`](docs/tableau-dashboard.md) and [`docs/tableau-sales-dashboard.md`](docs/tableau-sales-dashboard.md).

## Project structure
```
src/            pipeline: config, db schema, snapshot loader, API client, enrichment, export, features,
                sales_history.py (parse and load saved sales pages), sales_features.py (sales per year, price index, trend)
sql/views.sql   views for the current collection and the dashboard table
notebooks/      01_cleaning_eda.ipynb - data quality, value distribution, price drivers, segments
                02_sales_history.ipynb - pilot: asking vs sale price, sales per year, condition, price trend
docs/           build guides for both dashboards, chart images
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
- **Sales-history pilot:** a small, non-random sample (30 records); the pages are saved by hand; Discogs shows only the last 30 sales per record; sales mix conditions and years; the trend and outlook are exploratory (no back-test).

## Next steps
- Widen the sales-history sample as more records are audited, and use it to calibrate the asking prices of the whole collection.
- Condition-aware prices: price each of my copies by its own condition, now that sales by condition are available.
- A proper price forecast: a larger sample, a back-test against a simple baseline, and seasonality.
- Pull the collection directly from the Discogs API instead of exporting CSVs.

*Optional manual override: `python -m src.keep add <release_id> "reason"` marks a release as keep outside Discogs; the normal way is the Discogs `Keep` folder.*
