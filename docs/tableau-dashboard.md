# Tableau Public dashboard: build guide

Data source: `exports/dashboard_analysis.csv` (written by `notebooks/01_cleaning_eda.ipynb`).
One row per release, 678 rows. Prices are the **lowest asking price** on Discogs (EUR), not sale prices.

## Numbers to check your dashboard against (snapshot of 9 Dec 2026, 48 keepers)
| Check | Value |
|---|---|
| Records for sale (`sell_candidate` = True) | 625 |
| Asking-price floor of sellable copies (`sum of sellable_value`) | EUR 7,666 |
| Records kept (`sum of keep`) | 47 releases (48 copies; one spare copy stays sellable) |
| Asking-price floor of kept records | EUR 710 |
| High value + high demand | 106 records, EUR 3,836 (half of the sellable value) |

If your numbers differ after a later snapshot, that is expected - these are only for the first build.

## 0. Test the re-upload FIRST (10 minutes)
The collection changes during the audit, so the dashboard must be refreshable. In Tableau Public (web editor):
upload the CSV, save a tiny test viz, then try to replace/refresh the data with a changed copy of the same file.
If the web editor cannot replace a file, use the fallback: put the CSV into a Google Sheet and connect to that instead.

## 1. Connect
tableau.com/public -> Create -> Web Authoring -> upload `dashboard_analysis.csv`.
Check the data types: `release_id` as a dimension (not a measure), `first_added` as date, `keep`, `sell_candidate` as Boolean/number.

## 2. Colours (use the same for every sheet; they match the notebook)
| `sell_segment` | Colour | Meaning |
|---|---|---|
| High value, high demand | #257de0 (blue) | sell first |
| High value, low demand | #f47230 (orange) | check price against sale history |
| Low value, high demand | #8dbcf0 (light blue) | popular but cheap |
| Low value, low demand | #cfcfcf (light grey) | not worth the effort one by one |
| Keep (not for sale) | #2b2b2b (dark grey) | decided: keep |
| No price | #ededed (very light grey) | nothing for sale on Discogs |

Always label the segments directly (name on the bar / in the tooltip) - never rely on colour alone.

## 3. Sheets
1. **KPIs (four number tiles)**
   - Records for sale: `COUNTD(IF [sell_candidate] THEN [release_id] END)` (calculated field)
   - Asking-price floor, sellable: `SUM([sellable_value])`
   - Records kept: `SUM([keep])`
   - Asking-price floor of kept records: `SUM(IF [keep] = 1 THEN [floor_value] END)`
2. **Segments**: bar chart. Rows: `sell_segment` (sort manually in the order of the table above). Columns: `COUNTD(release_id)`.
   Colour by `sell_segment`. Tooltip: also `SUM(sellable_value)`.
3. **Supply vs demand**: scatter. Columns: `num_for_sale`, rows: `community_want` (aggregations off: Analysis -> Aggregate Measures off, or use as dimensions).
   Edit both axes to a logarithmic scale. Detail: `release_id`, `artist`, `title`. Colour: `sell_segment`. Tooltip: artist - title, lowest price, want, for sale.
4. **Sell shortlist**: table. Rows: `artist`, `title`, `label`, `released_year`. Columns (measure values): `lowest_price`, `num_for_sale`, `community_want`.
   Filters: `sell_candidate` = True, `sell_segment` = High value, high demand. Sort by `lowest_price` descending.
5. *(optional)* **Price by style**: bar of median `lowest_price` by `primary_style`, only styles with at least 15 records (see the notebook).

## 4. Dashboard
- Layout: title on top ("Keep or sell? My record collection"), KPI row, then Segments (left) + Supply vs demand (right), shortlist below.
- Filter action: clicking a segment bar filters the scatter and the shortlist (Dashboard -> Actions -> Filter, source = Segments sheet, target = all others).
- Quick filters (single row): `primary_style`, `decade`, `format_group`, `price_tier`.
- Subtitle or footnote (visible!): "Value = lowest asking price on Discogs, December 2026. Not a sale price. Condition is not considered yet."

## 5. Publish
Save to Tableau Public. Note that **the workbook and its data become public** (anyone can download the data). That is fine for this project, but keep columns you would not publish out of the file.
Put the link into the README.

## 6. Refreshing during the audit
Export from Discogs -> `load_snapshot` -> `enrich` -> `export` -> run the notebook -> refresh the data in Tableau (see step 0).
Freeze the data around Thu 17 Dec so the dashboard does not change before the presentation.
