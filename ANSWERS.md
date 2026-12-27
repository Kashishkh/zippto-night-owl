# The 12 answers and their queries

Tables `orders`, `raw`, `dedup` are built by `sql/01_clean.sql`.

## Q1

```sql
SELECT count(*) AS delivered_orders FROM orders;
```

```
 delivered_orders
           316981
```

## Q2

```sql
SELECT city, round(sum(gmv),2) AS gmv, round(sum(refund),2) AS refunds, round(sum(gmv-refund),2) AS net_gmv
FROM orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
```

```
     city         gmv   refunds     net_gmv
Bengaluru 32768928.70 645156.96 32123771.74
   Mumbai 29750190.00 586162.51 29164027.49
 Gurugram 17351666.92 334294.26 17017372.66
Hyderabad 17133019.82 317167.30 16815852.52
```

## Q3

```sql
SELECT round(100*avg(is_night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
```

```
 night_share_pct
           16.89
```

## Q4

```sql
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

```
 is_night    aov
     True 475.08
    False 575.30
```

## Q5

```sql
SELECT is_night, round(100*avg(on_time::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

```
 is_night  on_time_pct
     True        80.31
    False        66.58
```

## Q6 (store-nights = 16 night stores x 56 nights; the total is charged even if a store-night is empty)

```sql
WITH fixed AS (SELECT 2300.0 * (SELECT count(*) FROM read_csv('data/stores.csv') WHERE night_enabled)
  * (date_diff('day', DATE '2026-09-28', (SELECT max(ts)::DATE FROM orders))+1) AS cost)
SELECT is_night, round((sum(net_revenue-rider-packaging) - CASE WHEN is_night THEN any_value(cost) ELSE 0 END)/count(*),2) AS cm_per_order,
  round((sum(net_revenue-rider-packaging-refund) - CASE WHEN is_night THEN any_value(cost) ELSE 0 END)/count(*),2) AS cm_if_refunds_deducted
FROM orders, fixed WHERE since_launch GROUP BY is_night ORDER BY 1 DESC;
```

```
 is_night  cm_per_order  cm_if_refunds_deducted
     True        -21.52                  -34.44
    False         97.17                   86.76
```

## Q7

```sql
SELECT city, round(avg(cm),2) AS night_cm_per_order FROM orders WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
```

```
     city  night_cm_per_order
Hyderabad              -52.14
 Gurugram              -50.65
   Mumbai               -9.41
Bengaluru               -1.77
```

## Q8

```sql
SELECT count(*) AS night_customers, count(*) FILTER (n>=2) AS repeaters, round(100.0*count(*) FILTER (n>=2)/count(*),2) AS repeat_pct
FROM (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1);
```

```
 night_customers  repeaters  repeat_pct
            8968       7687       85.72
```

## Q9

```sql
SELECT is_night, round(100*sum(refund)/sum(gmv),2) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

```
 is_night  refund_rate_pct
     True             2.72
    False             1.81
```

## Q10

```sql
SELECT (SELECT count(*) FROM raw) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

```
 duplicate_rows_removed
                   3702
```

## Q11

```sql
SELECT count(*) AS utc_raw_rows FROM read_csv('data/orders.csv.gz', types={'created_at':'VARCHAR'}) WHERE created_at LIKE '%Z';
```

```
 utc_raw_rows
       102224
```

## Q12

```sql
WITH u AS (SELECT a.experiment_group g, a.customer_id, count(o.order_id) n
  FROM read_csv('data/experiment_assignment.csv') a LEFT JOIN orders o
  ON o.customer_id=a.customer_id AND o.is_night AND o.since_launch GROUP BY ALL),
m AS (SELECT g, count(*) users, sum(n) night_orders, avg(n) per_user FROM u GROUP BY g)
SELECT *, round(100*(per_user/(SELECT per_user FROM m WHERE g='control')-1),2) AS lift_pct FROM m ORDER BY g;
```

```
            g  users  night_orders  per_user  lift_pct
      control  20902       13589.0  0.650129      0.00
free_delivery  21098       15754.0  0.746706     14.85
```