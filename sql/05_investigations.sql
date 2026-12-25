-- Independent exploratory queries for DuckDB from the repository root, after the build.
-- Example: python tools/investigate.py
SELECT city_id, sum(n) AS pair_days, sum(flagged) AS flagged_hours,
       round(100*sum(flagged)/(16*sum(n)),4) AS hour_pct,
       round(100*sum(flagged)/sum(sum(flagged)) OVER (),4) AS network_contribution_pct
FROM 'build/city_day.csv' GROUP BY 1 ORDER BY hour_pct DESC;

SELECT hour_start, sum(flagged) AS flagged,
       round(100*sum(flagged)/sum(n),4) AS hour_pct, sum(mixed_slots) AS flags_with_sales
FROM 'build/city_hour.csv' GROUP BY 1 ORDER BY hour_start;

SELECT day_key,sum(flagged) AS flagged,
       round(100*sum(flagged)/(16*sum(n)),4) AS hour_pct
FROM 'build/city_day.csv' GROUP BY 1 ORDER BY hour_pct DESC LIMIT 5;

SELECT price_band,holiday_flag,activity_flag,rain_flag,weekday_iso,sum(n) AS pair_days,
       round(100*sum(flagged)/(16*sum(n)),4) AS hour_pct,
       round(sum(sales_norm)/sum(n),5) AS mean_sales_norm,
       round(100*sum(sales_norm)/sum(sum(sales_norm)) OVER (PARTITION BY grouping_id(price_band,holiday_flag,activity_flag,rain_flag,weekday_iso)),4) AS volume_pct
FROM 'build/context.csv' GROUP BY GROUPING SETS ((price_band),(holiday_flag),(activity_flag),(rain_flag),(weekday_iso))
ORDER BY 1,2,3,4,5;

SELECT dt>='2024-06-19' AS latest,count(*) AS pair_days,
       100*avg(stock_hour6_22_cnt)/16 AS hour_pct,100*avg((stock_hour6_22_cnt>0)::INT) AS affected_pct
FROM 'data/raw/train.parquet' WHERE dt>='2024-06-12' GROUP BY 1 ORDER BY 1;

SELECT city_id,store_id,product_id,
       sum(stock_hour6_22_cnt) FILTER (dt<'2024-06-19') AS prior_h,
       sum(stock_hour6_22_cnt) FILTER (dt>='2024-06-19') AS current_h
FROM 'data/raw/train.parquet'
WHERE product_id=751 AND dt>='2024-06-12' GROUP BY ALL ORDER BY 1,2;
