-- -1 denotes the independently ranked network. Keep nonmatches for support.
WITH scopes AS (
    SELECT city_id AS scope_id, * FROM weekly
    UNION ALL SELECT -1, * FROM weekly
), reference AS (
    SELECT scope_id, as_of, store_id, product_id, delta_h, current_h,
        affected_days, active_clear_28, persistent,
        rising AND row_number() OVER (
            PARTITION BY scope_id, rising
            ORDER BY delta_h DESC, current_h DESC, store_id, product_id
        ) <= 10 AS reference_top
    FROM scopes
), grid AS (
    SELECT *, delta_h >= extra_h AND affected_days >= min_days AND active_clear_28 >= 4 AS hit
    FROM reference CROSS JOIN (VALUES (8),(16),(24)) h(extra_h)
    CROSS JOIN (VALUES (2),(3),(5)) d(min_days)
), ranked AS (
    SELECT *, hit AND row_number() OVER (
        PARTITION BY scope_id, extra_h, min_days, hit
        ORDER BY delta_h DESC, current_h DESC, store_id, product_id
    ) <= 10 AS in_top
    FROM grid
)
SELECT as_of, scope_id, min_days, extra_h, 4 AS min_active,
    count(*) AS support, countif(hit) AS rising_count,
    countif(persistent) AS persistent_count, countif(hit AND persistent) AS overlap_count,
    countif(hit OR persistent) AS distinct_alerts,
    countif(in_top) AS top_count, countif(reference_top) AS reference_count,
    countif(in_top AND reference_top) AS top_intersection,
    countif(in_top OR reference_top) AS top_union,
    top_intersection / nullif(top_union, 0) AS jaccard
FROM ranked GROUP BY as_of, scope_id, min_days, extra_h
