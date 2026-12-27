-- raw -> IST timestamps + canonical city. legacy_pos rows are UTC ("...Z").
CREATE TABLE raw AS SELECT * FROM read_csv('data/orders.csv.gz', types={'created_at':'VARCHAR'});
CREATE TABLE typed AS SELECT * EXCLUDE (city, created_at),
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
       THEN strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
       ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS ts
FROM raw;
-- one row per order_id (refunds are "<id>-R", so they are not collapsed into the sale)
CREATE TABLE dedup AS SELECT * FROM typed
  QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;
CREATE TABLE valid AS SELECT * FROM dedup WHERE NOT is_test;
CREATE TABLE refunds AS SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund
  FROM valid WHERE status='REFUNDED' GROUP BY 1;

-- one row per delivered order; refunds and costs attached to the ORIGINAL order time
CREATE TABLE orders AS
WITH d AS (
  SELECT v.*, coalesce(r.refund,0) AS refund, hour(ts) AS hr, hour(ts)<4 AS is_night,
         ts >= TIMESTAMP '2026-09-28' AS since_launch,
         date_trunc('week', ts)::DATE AS week
  FROM valid v LEFT JOIN refunds r USING (order_id) WHERE status='DELIVERED'),
c AS (
  SELECT d.*, a.experiment_group, h.rider_cost_per_order AS rider, 7.0 AS packaging,
    CASE WHEN is_night AND since_launch
         THEN 2300.0 / count(*) OVER (PARTITION BY store_id, ts::DATE, is_night) ELSE 0 END AS store_cost,
    0.22*(gmv-discount) + delivery_fee AS net_revenue
  FROM d JOIN read_csv('data/cost_rider_by_hour.csv') h ON h.hour=d.hr
  LEFT JOIN read_csv('data/experiment_assignment.csv') a USING (customer_id))
SELECT *, net_revenue - rider - packaging - store_cost AS cm,
  delivered_minutes <= promised_minutes AS on_time,
  CASE WHEN hr<4 THEN '00-04 night' WHEN hr<8 THEN '04-08' WHEN hr<12 THEN '08-12'
       WHEN hr<17 THEN '12-17' WHEN hr<22 THEN '17-22' ELSE '22-24' END AS hour_band
FROM c;
