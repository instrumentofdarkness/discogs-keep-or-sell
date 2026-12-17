# Tableau Public dashboard 2: what do records really sell for?

Data source: `exports/dashboard_sales.csv` (written by `notebooks/02_sales_history.ipynb`).
One row per **sale** (from the saved Discogs Sales History pages). Each row also carries the summary of its record (asking price, sales per year, ...), repeated on every row of that record.

This is a **second, separate workbook** (own public link), so the first dashboard stays untouched. The workbook and its data are public: the file holds sale dates, conditions and prices only, no seller comments.

**Important:** the record-level columns (`lowest_price`, `median_sold_recent`, `sales_per_year`, `sales_last_12m`, `num_for_sale`) repeat on every sale row. In Tableau set them to **Average** (never Sum), otherwise a record with 30 sales looks 30 times as expensive.

## Numbers to check against (17 Dec 2026 data, 30-record sample)
| Check | Value |
|---|---|
| Rows (sales) | 780 |
| Records | 30 |
| Records with 30 sales shown (page cap) | 25 (the others have 2 to 11 sales) |

## 1. Connect
tableau.com/public -> Create -> Web Authoring -> upload `dashboard_sales.csv`.
Check the data types: `release_id` as a dimension, `order_date` and `quarter` as dates, `media_condition` as a dimension.

## 2. Sheets
1. **Asking vs sold.** Rows: `record`. Columns: **Measure Values** with only `AVG(lowest_price)` and `AVG(median_sold_recent)`, colour by Measure Names (side-by-side bars). Sort by `lowest_price` descending. Title: "Asking floor vs median of the latest 10 sales (EUR)".
2. **Sales per year.** Rows: `record`. Columns: `AVG(sales_per_year)`, label on. Sort descending. Tooltip: `MAX(sales_last_12m)` and `last_12m_is_lower_bound`.
   Note: busy records show the last 30 sales only, so the yearly rate is computed over the time those sales span.
3. **Condition.** Rows: `media_condition` (manual order: Mint, Near Mint, Very Good Plus, Very Good, Good Plus). Columns: **Median** of `price_index` (measure dropdown -> Measure -> Median). Label: `COUNT(sale_no)` as "n". Add a reference line at 1 (Analytics pane -> Constant line). A value of 1.0 means "typical price for that record".
4. **Price index over time.** Columns: `order_date` as **Quarter** (continuous, exact date), filtered to 2022 or later. Rows: **Median** of `price_index`. Marks: circle, size = `COUNT(sale_no)`. Analytics pane -> **Trend line** (linear). Reference line at 1.

## 3. Dashboard
- Title: "What do records really sell for?"
- Layout: two by two grid (sheets 1 to 4), footnote below.
- Footnote (visible): "Sample of 10 audited records, not random. Source: Discogs Sales History (last 30 sales per record, saved by hand). Price index: sale price / the record's own median (1.0 = typical)."
- The forecast with its interval stays in the notebook (`docs/sales_trend.png`); the dashboard shows the trend line only.

## 4. Publish
Click **Publish** after every finished step. The public link comes from the published viz page (**Share**), not from the editor URL. Add it to the README next to the first dashboard.

## 5. Refreshing
1. Save new Sales History pages (File -> Save Page As -> "Webpage, HTML only") into `data/raw/sales_history/`.
2. `python -m src.sales_history data/raw/sales_history`
3. Run all cells of `notebooks/02_sales_history.ipynb` (writes `exports/dashboard_sales.csv`).
4. Tableau: Data Source page -> Connections -> **Edit connection** -> upload `dashboard_sales.csv` with the **same file name** -> **Replace and Update** -> **Update now** -> check the row count -> **Publish**.
