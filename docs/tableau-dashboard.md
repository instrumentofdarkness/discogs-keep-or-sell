# Tableau Public dashboard: build and refresh guide

Data source: `exports/dashboard_analysis.csv` (written by `notebooks/01_cleaning_eda.ipynb`).
One row per release. Prices are the **lowest asking price** on Discogs (EUR), not sale prices.

Tableau Public (web authoring) reads files, not MySQL, so the pipeline exports a CSV and the dashboard is refreshed by replacing that file. The published workbook and its data are public.

## Numbers to check the dashboard against (snapshot of 13 Dec 2026, 697 releases)
| Check | Value |
|---|---|
| Records for sale (`sell_candidate` = True) | 580 |
| Asking-price floor of sellable copies (`sum of sellable_value`) | EUR 7,102 |
| Records kept (`sum of keep`) | 112 releases (one release has a spare copy that stays sellable) |
| Asking-price floor of kept records | EUR 1,565 |
| High value + high demand (sell shortlist) | 96 records |
| Other segments | 46 high value/low demand, 37 low value/high demand, 401 low value/low demand, 5 no price |

Later snapshots will differ. These numbers are only a check that a refresh worked.

## 1. Connect
tableau.com/public -> Create -> Web Authoring -> upload `dashboard_analysis.csv`.
Check the data types: `release_id` as a dimension (not a measure), `released_year` as a discrete dimension, `first_added` as date, `keep` and `sell_candidate` as Boolean or number.

## 2. Segments and colours
| `sell_segment` | Meaning |
|---|---|
| High value, high demand | sell first |
| High value, low demand | check the asking price against sale history |
| Low value, high demand | popular but cheap |
| Low value, low demand | not worth the effort one by one |
| Keep (not for sale) | decided: keep |
| No price | nothing for sale on Discogs |

Tableau Public (web) offers colour palettes, not custom hex values: pick a palette with clearly different colours per segment and label every segment directly (name on the bar or in the tooltip) - never rely on colour alone.

## 3. Sheets
1. **KPI sheets (four number tiles)**, one sheet each, value on Text:
   - Records for sale: `COUNTD(IF [sell_candidate] THEN [release_id] END)` (calculated field)
   - Asking-price floor, sellable: `SUM([sellable_value])`
   - Records kept: `SUM([keep])`
   - Asking-price floor of kept records: `SUM(IF [keep] = 1 THEN [floor_value] END)`
2. **Segments**: bar chart. Rows: `sell_segment` (sorted manually in the order of the table above). Columns: `COUNTD(release_id)`.
   Colour by `sell_segment`, count as label. Tooltip: also `SUM(sellable_value)`.
3. **Supply vs demand**: scatter. Columns: `num_for_sale` (copies for sale now), rows: `community_want` (people who want it), aggregation off.
   Edit both axes to a logarithmic scale. Detail: `release_id`, `artist`, `title`. Colour: `sell_segment`.
   Keep the x-axis range on **Automatic** (or fixed 1 to 300): a leftover fixed range cuts off releases with many copies for sale (up to about 270).
4. **Sell shortlist**: table. Rows: `Record` (artist - title), `label`, `released_year`, `release_id` (so records with the same artist, title, label and year stay separate rows). Columns: Measure Names, with Measure Values on Text: `lowest_price`, `community_want`, `num_for_sale`.
   Filters: `sell_candidate` = True, `sell_segment` = High value, high demand. Sort by `lowest_price` descending.

## 4. Dashboard
- Layout: title on top ("Keep or sell? My record collection"), KPI row, Segments (left) next to Supply vs demand (right), shortlist below, footnote.
- Filter action: Dashboard -> Actions -> Filter, source = Segments, target = Supply vs demand, **Run action on: Select** (without it, clicking a bar does nothing).
- Footnote (visible): "Value = lowest asking price on Discogs, December 2026. Not a sale price; condition not yet considered."

## 5. Publish
Click **Publish** after every finished step: if the web session disconnects, unpublished changes are lost.
The workbook and its data become public (anyone can download the data), so keep columns you would not publish out of the file.
The public link comes from the published viz page (**Share**), not from the editor URL. It is in the README.

## 6. Refreshing after each audit round
1. Discogs: move keepers into the `Keep` folder, export the collection, save the CSV in `data/raw/`.
2. Terminal: `python -m src.load_snapshot data/raw/<file>.csv`, then `python -m src.enrich`, then `python -m src.export`.
3. Notebook: run all cells of `notebooks/01_cleaning_eda.ipynb` (writes `exports/dashboard_analysis.csv`).
4. Tableau Public: Data Source page -> Connections dropdown -> **Edit connection** -> upload `dashboard_analysis.csv` with the **same file name** -> in the "Same File Name" dialog choose **Replace and Update** -> **Update now**.
5. Check the four KPI tiles against the notebook, check the scatter axis, then **Publish**.
6. Commit the notebook (CSV exports and `.env` stay out of git).

The data is frozen around Thu 17 Dec, so the dashboard does not change before the presentation.
