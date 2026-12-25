-- Historical exception queue for a human, not a forecast or an order.
-- Anchor is the last observed day, independent of wall clock.
CREATE TEMP VIEW candidates AS
WITH history AS (
    SELECT d.*, (a.cutoff-d.day_key) AS age_days
    FROM daily d CROSS JOIN (SELECT max(day_key) AS cutoff FROM daily) a
    WHERE day_key>a.cutoff-35
), pairs AS (
    SELECT city_id,store_id,product_id, max(day_key) AS as_of,
       sum(flagged) FILTER (age_days<7) AS current_h,
       sum(flagged) FILTER (age_days BETWEEN 7 AND 13) AS prior_h,
       sum(affected) FILTER (age_days<7) AS affected_days,
       sum(full_window) FILTER (age_days<7) AS full_days,
       countif(age_days>=7 AND flagged=0 AND window_sales_norm>0) AS active_clear_28,
       sum(window_sales_norm) FILTER (age_days<7) AS recent_sales_norm,
       string_agg(flagged::VARCHAR,',' ORDER BY day_key) FILTER (age_days<14) AS trace_14
    FROM history GROUP BY ALL
    HAVING count(*)=35
), peers AS (
    SELECT *, count(*) OVER (PARTITION BY product_id) AS sku_stores,
        countif(current_h=112) OVER (PARTITION BY product_id) AS sku_stores_full
    FROM pairs
)
SELECT *,current_h-prior_h AS delta_h,
       CASE WHEN full_days>=5 THEN 'Check listing' ELSE 'Check replenishment' END AS review_step
FROM peers
WHERE affected_days>=3 AND current_h-prior_h>=16 AND active_clear_28>=4;

CREATE TEMP VIEW review AS
SELECT * FROM candidates
QUALIFY row_number() OVER(PARTITION BY city_id ORDER BY delta_h DESC, current_h DESC, store_id, product_id)<=10;
