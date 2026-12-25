CREATE TEMP VIEW city_day AS
SELECT city_id,day_key,count(*) AS n, sum(flagged) AS flagged, sum(affected) AS affected,
    sum(full_window) AS full_window,sum(zero_days) AS zero_days, sum(sales_norm) AS sales_norm,
    sum(window_sales_norm) AS window_sales_norm
FROM daily GROUP BY ALL;

CREATE TEMP VIEW stores AS SELECT DISTINCT store_id, city_id FROM daily;
CREATE TEMP VIEW products AS
SELECT DISTINCT product_id, management_group_id,first_category_id,second_category_id,third_category_id FROM daily;
CREATE TEMP VIEW calendar AS
SELECT DISTINCT day_key, isodow(day_key) AS weekday_iso, date_trunc('week',day_key)::DATE AS week_start FROM daily;

CREATE TEMP VIEW store_summary AS
SELECT city_id, store_id,count(*) AS n, count(DISTINCT product_id) AS products,
       sum(flagged) AS flagged, sum(affected) AS affected, sum(full_window) AS full_window, sum(sales_norm) AS sales_norm
FROM daily GROUP BY ALL;

CREATE TEMP VIEW categories AS
SELECT city_id,management_group_id,first_category_id,count(*) AS n, sum(flagged) AS flagged,
       sum(affected) AS affected, sum(full_window) AS full_window, sum(sales_norm) AS sales_norm
FROM daily GROUP BY ALL;

CREATE TEMP VIEW context AS
SELECT city_id, price_band, holiday_flag, activity_flag, rain_flag, isodow(day_key) AS weekday_iso,
       count(*) AS n, sum(flagged) AS flagged, sum(affected) AS affected, sum(sales_norm) AS sales_norm
FROM daily GROUP BY ALL;

-- Side-by-side expansion, never a Cartesian product between the lists.
CREATE TEMP VIEW city_hour AS
WITH slots AS (
    SELECT city_id, dt::DATE AS day_key, unnest(range(6,22)) AS hour_start,
           unnest(hours_stock_status[7:22]) AS status, unnest(hours_sale[7:22]) AS sold
    FROM raw
)
SELECT city_id,day_key,hour_start,count(*) AS n, sum(status) AS flagged,
       countif(status=1 AND sold>0) AS mixed_slots, sum(sold::DECIMAL(16,6)) AS sales_norm
FROM slots GROUP BY ALL;
