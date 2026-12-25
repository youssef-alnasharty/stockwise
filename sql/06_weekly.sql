-- review_window is restricted to the 35 dates ending at the bound cutoff.
WITH weeks AS (
    SELECT city_id, store_id, product_id, max(day_key) AS as_of,
        min(day_key) AS history_start,
        max(day_key)-13 AS prior_start, max(day_key)-6 AS current_start,
        sum(flagged) FILTER (age BETWEEN 7 AND 13) AS prior_h,
        sum(flagged) FILTER (age < 7) AS current_h,
        countif(age < 7 AND flagged > 0) AS affected_days,
        countif(age < 7 AND flagged = 16) AS full_days,
        countif(age >= 7 AND flagged = 0 AND qty > 0) AS active_clear_28,
        countif(age BETWEEN 7 AND 13 AND flagged >= 8) AS prior_high_days,
        countif(age < 7 AND flagged >= 8) AS current_high_days,
        sum(qty) FILTER (age BETWEEN 7 AND 13) AS prior_sales_norm,
        sum(qty) FILTER (age < 7) AS recent_sales_norm,
        string_agg(flagged::VARCHAR, ',' ORDER BY day_key) FILTER (age < 14) AS trace_14
    FROM review_window GROUP BY city_id, store_id, product_id
), rules AS (
    SELECT *, current_h-prior_h AS delta_h,
        (delta_h >= 16 AND affected_days >= 3 AND active_clear_28 >= 4) AS rising,
        (prior_high_days >= 5 AND current_high_days >= 5) AS persistent,
        full_days >= 5 AS listing_check,
        count(*) OVER sku AS sku_stores,
        countif(current_h = 112) OVER sku AS sku_stores_full
    FROM weeks WINDOW sku AS (PARTITION BY product_id)
)
SELECT *, rising AND persistent AS both_rules, rising OR persistent AS any_alert,
    rising AND row_number() OVER (
        PARTITION BY city_id, rising ORDER BY delta_h DESC, current_h DESC, store_id, product_id
    ) <= 10 AS shortlisted,
    $revision AS source_revision
FROM rules
