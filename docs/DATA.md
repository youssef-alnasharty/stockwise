# Data contract and metric dictionary

Use the [versioned source card](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/blob/c374e85975c82816c495acfa904cc55ab14a47d3/README.md), [paper](https://arxiv.org/abs/2505.16319) and [source lock](../source.lock.json). The data is historical, encoded and observational. The complete train file was profiled. The release lists a separate eval split of 350,000 rows. See the [separate final report](../aggregates/FINAL_EVALUATION.md) for holdout coverage. The article mentions 863 in places. This snapshot has **865 distinct train product IDs**, as counted directly.

## Input, one row per store × product × calendar date

| Input | DuckDB type | Interpretation / modeling availability |
|---|---|---|
| city_id, store_id | BIGINT | Coded location. Each store maps to exactly one city in train. |
| management_group_id, first_category_id, second_category_id, third_category_id, product_id | BIGINT | Coded product hierarchy. Use the full path. Each product maps to one path. No ordinal meaning. |
| dt | VARCHAR | Strict ISO date, no assigned timezone. Assume released local calendar ordering. |
| sale_amount | DOUBLE | Globally normalized 24-hour sales. Observed after day close. Never physical quantity, revenue, value or unobserved demand. |
| hours_sale | DOUBLE[ ] | 24 nonnegative values in order 00–23. Sum checked to absolute tolerance 1e−6. |
| stock_hour6_22_cnt | INTEGER | Count of flags in 16 monitored slots from 06 up to 22, excluding 22. |
| hours_stock_status | BIGINT[ ] | 24 binary hour flags. One contributes to the published count. A slot can contain sales too. |
| discount | DOUBLE | Multiplier with 1 as regular. Preserve 0 and >1 as review. Future observed values forbidden without as-of schedule. |
| holiday_flag, activity_flag | INTEGER | Binary source labels. A real known calendar could be available in advance. Source values are historical context only by default. |
| precpt, avg_temperature, avg_humidity, avg_wind_level | DOUBLE | Realized weather. Keep native scale. No inferred units, weather forecast or availability timestamps. |

All fields required. No missing keys, nulls or nested nulls, duplicate pair-days, short series, invalid dates, ambiguous mappings, negative sales, invalid list sizes or reconciliation failures permitted. Input bytes are locked before scanning. Null counts by field, context checks and watch counts live in quality.json. Fresh releases require a new contract, separate evidence and comparison. No implicit cleanup.

## Time axes

- Quantities in sales_norm cover 24 hours. Window quantities use Python indices [6:22] or DuckDB [7:22]. The window includes 21:00, excludes 22:00. Zero discrepancies against the provider count across 4.5M rows. Summaries use fixed-scale decimals for stable addition.
- A day with **no window flags** may still have outside-window flags. There are 708,781 such records. Only 1,799,213 observations have no flag in any of the 24 slots. Use the matching denominator for each training target.
- One monitored slot = one sampled store–SKU × one hour. Pair-days are not company calendar days. Ratios are sums divided by sums on the current scope. Never average city percentages. Hour share = Σflagged / (16 × pair-days). Affected share = Σ1[flagged>0] / pair-days. Full share uses 16 exactly. Undefined denominator means NA.
- The dashboard changes the trailing history on the top cards and charts. The review panel always compares 19–25 to 12–18 June 2024 and ignores that history toggle. City affects both. SKU peer counts explicitly span all sampled cities. IDs do not imply real customer identity, names or locations.

## Released objects

| Object | Grain and use |
|---|---|
| calendar, stores, products | Date, one per store, one per SKU respectively. ISO weekday 1 = Monday. |
| city_day | 1,620 city-dates. n is pair-days. flagged is hours. affected, full_window and zero_days count pair-days. |
| city_hour | 25,920 city-date-hour cells. n counts observed slots per cell. mixed_slots counts status 1 with positive sales. |
| store_summary | One per store over 90 days. products counts sampled products per store, not total listings. |
| categories | City, management group and first-level category over 90 days. |
| context | City × price group × holiday × activity × positive precipitation × ISO weekday. No joins to other aggregate facts. |
| review | At most ten rows per city. trace_14 is an ordered, quoted, comma-separated list of the last 14 daily flag counts. active_clear_28 excludes the most recent week. SKU peers use the whole panel. |
| FactDaily.parquet | Optional scalar projection for Power BI, IDs plus day_key, quantities, counts and context. No arrays. |
| quality.json / manifest.json | Contract results and SHA-256 for 9 CSVs, the quality report and the dashboard. Supplemental tests, screenshots and BI extract are separate. |

## Unavailable commercial inputs

Do not infer stock on hand or receipts from sold quantities. No reliable inventory by age, order history, packs, purchase prices, selling prices, margins, supplier lead-time distribution, minimum quantities, shelf life, write-offs, order calendar, active listing history, budget or substitution graph. Future scenarios supply explicit assumptions. A real pilot must obtain those inputs, define status granularity and validate the scaling conversion first.
