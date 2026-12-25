-- Each file is a single event day, sorted by store and product.
CREATE VIEW fct_pair_day AS
SELECT p.*, p.day_key AS event_day,
       p.day_key + INTERVAL 1 DAY AS assumed_available_at,
       l.loaded_at
FROM parts p JOIN partition_lineage l USING(day_key);

-- Keep the lists aligned. DuckDB pushes date predicates below UNNEST.
CREATE VIEW fct_pair_hour AS
SELECT day_key, city_id, store_id, product_id, unnest(range(6,22)) AS hour_start,
       unnest(hours_stock_status[7:22]) AS status,
       unnest(hours_sale[7:22])::DECIMAL(16,6) AS sold
FROM parts;

CREATE TABLE dim_date AS
SELECT DISTINCT day_key, isodow(day_key) AS weekday_iso,
       date_trunc('week',day_key)::DATE AS week_start FROM parts;
CREATE TABLE dim_store AS SELECT DISTINCT store_id,city_id FROM parts;
CREATE TABLE dim_product AS
SELECT DISTINCT product_id,management_group_id,first_category_id,second_category_id,third_category_id FROM parts;
ALTER TABLE dim_date ADD PRIMARY KEY(day_key);
ALTER TABLE dim_store ADD PRIMARY KEY(store_id);
ALTER TABLE dim_product ADD PRIMARY KEY(product_id);

CREATE TABLE mart_city_day AS
SELECT city_id,day_key,count(*) AS n,sum(flagged) AS flagged,sum(affected) AS affected,
       sum(full_window) AS full_window,sum(zero_days) AS zero_days,
       sum(sales_norm) AS sales_norm,sum(window_sales_norm) AS window_sales_norm
FROM parts GROUP BY ALL;

CREATE TABLE mart_coverage AS
SELECT day_key, count(*) AS pair_days, count(DISTINCT store_id) AS stores,
       count(DISTINCT product_id) AS products, count(DISTINCT city_id) AS cities,
       countif(price_band='review') AS price_reviews,
       countif(full_window=1 AND window_sales_norm>0) AS full_with_sales
FROM parts GROUP BY day_key;

-- Forecast issue at the previous close. No realized target-day inputs.
CREATE VIEW feature_history AS
SELECT day_key AS observed_day, day_key+1 AS target_day, store_id, product_id,
       window_sales_norm AS previous_sales, flagged AS previous_flags,
       assumed_available_at FROM fct_pair_day;
CREATE MACRO features_as_of(cutoff) AS TABLE
SELECT * FROM feature_history WHERE observed_day <= cutoff::DATE
AND assumed_available_at <= cutoff::DATE + INTERVAL 1 DAY;

CREATE VIEW bi_daily AS
SELECT day_key,store_id,product_id,sales_norm,window_sales_norm,flagged,affected,
       full_window,zero_days,price_band,holiday_flag,activity_flag,rain_flag,avg_temperature
FROM parts;
