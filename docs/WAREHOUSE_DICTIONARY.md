# Warehouse data dictionary

The [input contract](DATA.md) defines the 19 original fields, native types and missing business inputs. The machine-readable schema for each approved snapshot is in its manifest under `schema`. Inspect actual SQL types with `DESCRIBE fct_pair_day`. All quantities are normalized on the published scale. No currency, physical unit, imputed demand or inventory balance is implied.

## Dimensions and detailed facts

| Relation and grain | Fields and definitions |
|---|---|
| dim_date · day_key DATE | weekday_iso is 1 Monday through 7 Sunday. week_start is Monday. Only loaded dates are present. |
| dim_store · store_id BIGINT | city_id BIGINT from the unique observed mapping. DimCity for Power BI is the distinct projection of this field. |
| dim_product · product_id BIGINT | management_group_id, first_category_id, second_category_id, third_category_id together identify the full coded path. |
| parts · day_key, store_id, product_id | Internal partition view. Contains the dimension codes, daily metrics and raw context. No transaction metadata. |
| partition_lineage · day_key | loaded_at records partition ingestion as TIMESTAMPTZ. source_sha identifies the supplying bytes. Reuse retains the original ingestion time. |
| fct_pair_day · day_key, store_id, product_id | event_day equals day_key, converted from dt. assumed_available_at is simulated next midnight. loaded_at comes from lineage. |
| fct_pair_hour · day_key, store_id, product_id, hour_start | city_id, hour_start 6–21, status 0/1 and sold DECIMAL(16,6). Starting hour is inclusive. Position h+1 in both original 24-element lists. |
| feature_history · observed_day, store_id, product_id | target_day = observed_day + 1. previous_sales is the observed 16h quantity and previous_flags the 16h count. assumed_available_at comes from the observed day. Query through features_as_of(closed_date). |
| bi_daily · same grain as fct_pair_day | Scalar 14-column projection with date and pair keys, sales_norm, window_sales_norm, flagged, affected, full_window, zero_days, price_band, holiday_flag, activity_flag, rain_flag and avg_temperature. |

### Pair-day measures and context

| Fields | Definition |
|---|---|
| sale_amount, hours_sale, hours_stock_status | Original DOUBLE daily sales, 24 DOUBLE quantities and 24 BIGINT statuses in 00–23 order. |
| sales_norm, window_sales_norm | DECIMAL(16,6) full daily quantity and sum of hours_sale[7:22] respectively. |
| flagged, affected, full_window, zero_days | Source stock_hour6_22_cnt, indicator of at least one flag, indicator of all 16 and indicator of zero 24h sales respectively. |
| discount, price_band | Original multiplier. Standard for 1, discounted for (0,1), review for zero or above one. Stored labels are lowercase. |
| holiday_flag, activity_flag | Historical binary labels. |
| precpt, rain_flag, avg_temperature, avg_humidity, avg_wind_level | Native observations. rain_flag is one for positive precpt. No future measured context is returned by the feature macro. |

## Marts

| Relation and key | Contents |
|---|---|
| mart_city_day · city_id, day_key | n pair-days. Sums of flagged hours, affected, full_window, zero_days, sales_norm and window_sales_norm. Divide flagged by 16 times n and affected by n. |
| mart_city_hour · city_id, day_key, hour_start | n slots, flagged slots, mixed_slots with a flag and positive sales, sales_norm in that hour. |
| mart_coverage · day_key | pair_days, distinct stores, products and cities, price_reviews, full_with_sales counting fully flagged windows with positive in-window sales. |
| mart_review · as_of, store_id, product_id | All eligible pairs including non-alerts. city_id, history_start, prior_start, current_start and source_revision identify scope and base revision. Use the partition manifest to identify corrections. |
| mart_sensitivity · as_of, scope_id, min_days, extra_h | One alternative. scope_id = −1 is the independently ranked network. min_active stays 4. Rows cannot be summed across thresholds. |

Review fields prior_h and current_h total seven days each. delta_h is current minus prior. affected_days and full_days cover the latest week. prior_high_days and current_high_days count days with at least eight flags. active_clear_28 counts positive clear windows before the latest week. prior_sales_norm and recent_sales_norm use 16h. trace_14 lists flags chronologically. sku_stores and sku_stores_full count all sampled stores for the product and those with 112 recent flags. Boolean rising, persistent, both_rules, any_alert, listing_check and shortlisted follow the [approved memo](REVIEW_2.1.md).

Grid support is all pairs in scope. rising_count, persistent_count, overlap_count and distinct_alerts describe rule membership. top_count and reference_count are capped at ten each. top_intersection and top_union count unique keys. jaccard divides intersection by union and is NULL for two empty sets.

## Catalog

SQLite runs is keyed by run_id. previous_success points to the active successful run at admission. started_utc and finished_utc are ISO UTC timestamps. status is running, failed, interrupted or success. parameters stores the requested bounds, correction or rollback. split is train. code_version identifies the executable transformation. source_checksum is the selected file SHA-256 or the date-to-source digest for rollback. data_version identifies logical contents. quality holds successful totals. error records failures. snapshot identifies the physical folder. manifest_sha protects the manifest. Fields unavailable before failure can be NULL. The singleton current row identifies the committed run. A rollback creates a new run referencing an existing snapshot.
