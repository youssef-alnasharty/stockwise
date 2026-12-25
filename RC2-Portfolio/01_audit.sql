-- DuckDB LISTs are 1-based, both bounds inclusive. These are the 16 slots 06..21.
SELECT
    count(*) AS n, count(DISTINCT city_id) AS cities, count(DISTINCT store_id) AS stores,
    count(DISTINCT product_id) AS products, count(DISTINCT dt) AS days,
    min(dt) AS "start", max(dt) AS "end",
    countif(try_cast(dt AS DATE) IS NULL OR strftime(try_cast(dt AS DATE),'%Y-%m-%d') <> dt) AS invalid_dates,
    countif(least(city_id,store_id,management_group_id,first_category_id,second_category_id,
                  third_category_id,product_id)<0) AS invalid_ids,
    countif(try_cast(sale_amount AS DECIMAL(16,6)) IS NULL OR NOT isfinite(sale_amount) OR sale_amount<0 OR list_min(hours_sale)<0
            OR NOT isfinite(list_sum(hours_sale))) AS invalid_sales,
    countif(len(hours_sale)<>24 OR len(hours_stock_status)<>24 OR
            list_count(hours_sale)<>24 OR list_count(hours_stock_status)<>24) AS invalid_lists,
    countif(list_min(hours_stock_status)<0 OR list_max(hours_stock_status)>1
            OR stock_hour6_22_cnt NOT BETWEEN 0 AND 16
            OR holiday_flag NOT IN (0,1) OR activity_flag NOT IN (0,1)) AS invalid_flags,
    countif(list_sum(hours_stock_status[7:22])<>stock_hour6_22_cnt) AS status_mismatch,
    countif(abs(list_sum(hours_sale)-sale_amount)>1e-6) AS sales_mismatch,
    countif(NOT isfinite(discount) OR discount<0 OR NOT isfinite(precpt) OR precpt<0
        OR NOT isfinite(avg_temperature) OR NOT isfinite(avg_humidity) OR avg_humidity NOT BETWEEN 0 AND 100
        OR NOT isfinite(avg_wind_level) OR avg_wind_level<0) AS invalid_context,
    countif(discount=0) AS discount_zero, countif(discount>1) AS discount_above_one,
    countif(stock_hour6_22_cnt=16 AND sale_amount>0) AS full_window_with_daily_sales,
    countif(stock_hour6_22_cnt=16 AND list_sum(hours_sale[7:22])>0) AS full_window_with_window_sales,
    countif(stock_hour6_22_cnt=0 AND list_sum(hours_stock_status)>0) AS only_outside_window,
    countif(list_sum(hours_stock_status)=0) AS clear_all_24,
    countif(sale_amount=0 AND stock_hour6_22_cnt>0) AS zero_affected,
    countif(sale_amount=0) AS zero_days,
    countif(stock_hour6_22_cnt>0) AS affected, countif(stock_hour6_22_cnt=16) AS full_window,
    sum(stock_hour6_22_cnt) AS flagged, sum(try_cast(sale_amount AS DECIMAL(16,6))) AS observed_norm
FROM raw;
