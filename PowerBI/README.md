# Power BI Desktop

The [PBIP](StockWise_3_1.pbip) includes the report and semantic model. Keep both sibling directories and the shared editor settings. The machine cache, local settings and historical extracts are excluded.

![Network overview](../docs/images/01-Network.jpg)

## Generate the eight training derivatives

Use the [Python environment](../docs/reproduction.md) from the repository root. Place the pinned training file at `data/raw/train.parquet` or run `python -m stockwise fetch` to retrieve that file alone.

```sh
python -m stockwise verify
python -m stockwise run
python -m stockwise compare
python -m stockwise bi
python -m stockwise review-v2 --as-of 2024-06-25
python tools/historical.py
```

The last command stages FactDaily.parquet, stores.csv, products.csv, calendar.csv, city_hour.csv, review.csv, weekly.csv and sensitivity.csv under `Historical`. It checks [all eight SHA-256 values](../docs/Historical-hashes.json) and refuses to replace an existing folder. If a file differs, check the source revision and DuckDB version before refreshing.

## Refresh and inspect

1. Open StockWise_3_1.pbip in Power BI Desktop with project support enabled. The first open may show empty visuals until refresh.
2. Choose **Transform data → Edit parameters** or **Power Query Editor → Manage Parameters**. Set **HistoricalFolder** to the absolute folder containing the eight files. Replace the portable default `C:\StockWise\Historical`. Omit quotes and filenames.
3. Apply changes, review local permissions and refresh. Nine partitions read the eight files. DimCity derives distinct city IDs from stores.csv. Parallel loading is disabled in the shared editor settings.
4. On Investigations, right-click store 636 for SKU 751 and choose **Drill through → Case detail**. Check the prior and recent flagged hours against the [case memo](../docs/REVIEW_2.1.md).

![Case detail drill-through](../docs/images/06-Case-detail.jpg)

The original 3.1 review recorded three successful refresh sessions on one Windows machine. Cross-machine refresh remains unverified. Keep local changes to HistoricalFolder out of commits.
