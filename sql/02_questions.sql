-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv),2) AS gmv, round(sum(refund),2) AS refunds, round(sum(gmv-refund),2) AS net_gmv
FROM orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
-- Q3
SELECT round(100*avg(is_night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT is_night, round(100*avg(on_time::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6 (store-nights = 16 night stores x 56 nights; the total is charged even if a store-night is empty)
WITH fixed AS (SELECT 2300.0 * (SELECT count(*) FROM read_csv('data/stores.csv') WHERE night_enabled)
  * (date_diff('day', DATE '2026-09-28', (SELECT max(ts)::DATE FROM orders))+1) AS cost)
SELECT is_night, round((sum(net_revenue-rider-packaging) - CASE WHEN is_night THEN any_value(cost) ELSE 0 END)/count(*),2) AS cm_per_order,
  round((sum(net_revenue-rider-packaging-refund) - CASE WHEN is_night THEN any_value(cost) ELSE 0 END)/count(*),2) AS cm_if_refunds_deducted
FROM orders, fixed WHERE since_launch GROUP BY is_night ORDER BY 1 DESC;
-- Q7
SELECT city, round(avg(cm),2) AS night_cm_per_order FROM orders WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- Q8
SELECT count(*) AS night_customers, count(*) FILTER (n>=2) AS repeaters, round(100.0*count(*) FILTER (n>=2)/count(*),2) AS repeat_pct
FROM (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1);
-- Q9
SELECT is_night, round(100*sum(refund)/sum(gmv),2) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT count(*) FROM raw) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_raw_rows FROM read_csv('data/orders.csv.gz', types={'created_at':'VARCHAR'}) WHERE created_at LIKE '%Z';
-- Q12
WITH u AS (SELECT a.experiment_group g, a.customer_id, count(o.order_id) n
  FROM read_csv('data/experiment_assignment.csv') a LEFT JOIN orders o
  ON o.customer_id=a.customer_id AND o.is_night AND o.since_launch GROUP BY ALL),
m AS (SELECT g, count(*) users, sum(n) night_orders, avg(n) per_user FROM u GROUP BY g)
SELECT *, round(100*(per_user/(SELECT per_user FROM m WHERE g='control')-1),2) AS lift_pct FROM m ORDER BY g;
