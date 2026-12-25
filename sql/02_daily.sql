-- No imputation, no row suppression. sales_norm is the full calendar day.
CREATE TEMP TABLE daily AS
SELECT city_id, store_id, management_group_id, first_category_id, second_category_id,
       third_category_id, product_id, dt::DATE AS day_key, sale_amount::DECIMAL(16,6) AS sales_norm,
       list_sum(hours_sale[7:22])::DECIMAL(16,6) AS window_sales_norm,
       stock_hour6_22_cnt AS flagged, (stock_hour6_22_cnt>0)::INT AS affected,
       (stock_hour6_22_cnt=16)::INT AS full_window, (sale_amount=0)::INT AS zero_days,
       CASE WHEN discount=1 THEN 'standard' WHEN discount>0 AND discount<1 THEN 'discounted'
            ELSE 'review' END AS price_band,
       holiday_flag, activity_flag, (precpt>0)::INT AS rain_flag, avg_temperature
FROM raw;
