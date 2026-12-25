"""Reconcile release CSVs with the independent scalar BI extract and fixed UI."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
UI = ROOT / "frontend/src/generated/snapshot.json"


def check(con, sql, expected):
    actual = con.sql(sql).fetchall()
    if actual != expected:
        raise ValueError(f"{sql}: {actual[:3]} != {expected[:3]}")


def verify_grid(con, directory):
    """Independent ranks from BI weeks. Python sets handle overlaps and empty lists."""
    scopes = defaultdict(list)
    stores, full = Counter(), Counter()
    for store, sku, city, prior, current, affected, _, active, persistent, _ in con.sql(
        "SELECT * FROM weeks"
    ).fetchall():
        stores[sku] += 1
        full[sku] += current == 112
        row = (prior-current, -current, store, sku, affected, active, persistent)
        scopes[city].append(row)
        scopes[-1].append(row)
    for sku, n, k in con.sql("SELECT DISTINCT product_id,sku_stores,sku_stores_full FROM weekly").fetchall():
        assert (n,k) == (stores[sku],full[sku])
    with (directory / "sensitivity.csv").open(encoding="utf-8") as handle:
        cells = {(int(r["scope_id"]),int(r["min_days"]),int(r["extra_h"])):r
                 for r in csv.DictReader(handle)}
    for scope, rows in scopes.items():
        rows.sort()
        persistent = {x[2:4] for x in rows if x[-1]}

        def hits(days, hours):
            return [x[2:4] for x in rows if -x[0]>=hours and x[4]>=days and x[5]>=4]

        reference = set(hits(3,16)[:10])
        for days in (2,3,5):
            for hours in (8,16,24):
                r = cells[scope,days,hours]
                matching = hits(days,hours)
                rising, top = set(matching), set(matching[:10])
                shared, union = len(reference & top), len(reference | top)
                expected = dict(support=len(rows), rising_count=len(rising),
                    persistent_count=len(persistent), overlap_count=len(persistent & rising),
                    distinct_alerts=len(persistent | rising), top_count=len(top),
                    reference_count=len(reference), top_intersection=shared, top_union=union)
                for key, value in expected.items():
                    assert int(r[key]) == value, (scope,days,hours,key)
                if union:
                    assert abs(float(r["jaccard"])-shared/union)<1e-12
                else:
                    assert not r["jaccard"]
    print(directory.name, "SKU denominators and",len(cells),"sensitivity cells OK")


def verify(con, cutoff):
    directory = BUILD / "v2.1" / cutoff
    for name in ("weekly", "shortlist", "sensitivity"):
        con.read_csv(str(directory / f"{name}.csv"), header=True).create_view(name, replace=True)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE weeks AS
        SELECT store_id,product_id,city_id,
            sum(flagged) FILTER (day_key BETWEEN $d::DATE-13 AND $d::DATE-7) AS prior_h,
            sum(flagged) FILTER (day_key > $d::DATE-7) AS current_h,
            countif(day_key > $d::DATE-7 AND flagged>0) AS affected_days,
            countif(day_key > $d::DATE-7 AND flagged=16) AS full_days,
            countif(day_key <= $d::DATE-7 AND flagged=0 AND window_sales_norm>0) AS active_clear_28,
            countif(day_key BETWEEN $d::DATE-13 AND $d::DATE-7 AND flagged>=8) >= 5
              AND countif(day_key > $d::DATE-7 AND flagged>=8) >= 5 AS persistent,
            string_agg(flagged::VARCHAR,',' ORDER BY day_key) FILTER (day_key>$d::DATE-14) AS trace_14
        FROM fact WHERE day_key BETWEEN $d::DATE-34 AND $d::DATE GROUP BY ALL
    """, {"d": cutoff})
    check(con, """SELECT count(*),count(distinct(store_id,product_id)) FROM weekly""",
          [(50000,50000)])
    check(con, """SELECT count(*) FROM (SELECT * FROM weeks EXCEPT SELECT store_id,product_id,
        city_id,prior_h,current_h,affected_days,full_days,active_clear_28,persistent,trace_14 FROM weekly)""", [(0,)])
    check(con, """SELECT count(*) FROM weekly WHERE rising <> (current_h-prior_h>=16
        AND affected_days>=3 AND active_clear_28>=4) OR listing_check<>(full_days>=5)
        OR any_alert<>(rising OR persistent) OR both_rules<>(rising AND persistent)""", [(0,)])
    check(con, """WITH expected AS (
        SELECT store_id,product_id FROM weeks WHERE current_h-prior_h>=16 AND affected_days>=3
        AND active_clear_28>=4 QUALIFY row_number() OVER (PARTITION BY city_id
        ORDER BY current_h-prior_h DESC,current_h DESC,store_id,product_id)<=10)
        SELECT count(*) FROM expected FULL JOIN shortlist USING(store_id,product_id)
        WHERE expected.product_id IS NULL OR shortlist.product_id IS NULL""", [(0,)])
    check(con, """SELECT count(*),count(distinct(scope_id,min_days,extra_h)) FROM sensitivity""", [(171,171)])
    check(con, """WITH counts AS (SELECT coalesce(city_id,-1) scope_id,count(*) n,
        countif(rising) r,countif(persistent) p,countif(both_rules) b,countif(any_alert) a
        FROM weekly GROUP BY GROUPING SETS ((city_id),()))
        SELECT count(*) FROM counts JOIN sensitivity USING(scope_id)
        WHERE extra_h=16 AND min_days=3 AND (n,r,p,b,a) =
        (support,rising_count,persistent_count,overlap_count,distinct_alerts)""", [(19,)])
    verify_grid(con, directory)
    totals = con.sql("""SELECT countif(rising),countif(persistent),countif(both_rules),
        countif(any_alert),countif(shortlisted) FROM weekly""").fetchone()
    print(cutoff, "50000 weekly histories OK. Rising, persistent, both, unique, shortlist", totals)
    if cutoff == "2024-06-25":
        assert totals == (8271,350,39,8582,173)
        snapshot = json.loads(UI.read_bytes())
        actual = con.sql("""SELECT city_id,store_id,product_id,trace_14,prior_sales_norm,
            recent_sales_norm,active_clear_28,shortlisted FROM weekly ORDER BY store_id,product_id""").fetchall()
        for row, (city,store,sku,_,trace,prior,qty,active,short) in zip(actual,snapshot["pairs"],strict=True):
            if row != (city,store,sku,",".join(str(ord(x)-65) for x in trace),prior,qty,active,short):
                raise ValueError(f"UI mismatch at {store}-{sku}")
        check(con, "SELECT prior_h,current_h,sku_stores_full,sku_stores FROM weekly WHERE store_id=636 AND product_id=751", [(3,112,4,4)])
        check(con, "SELECT count(*) FROM shortlist WHERE listing_check", [(41,)])


with duckdb.connect(config={"threads":4}) as db:
    db.read_parquet(str(BUILD / "FactDaily.parquet")).create_view("daily")
    db.read_csv(str(BUILD / "stores.csv")).create_view("stores")
    db.read_csv(str(BUILD / "city_hour.csv")).create_view("hours")
    db.execute("CREATE VIEW fact AS SELECT * FROM daily JOIN stores USING(store_id)")
    check(db, """SELECT count(*),sum(flagged),sum(affected),sum(full_window),
        sum(sales_norm)*1000000,sum(window_sales_norm)*1000000 FROM fact""",
          [(4500000,14311536,1992006,181791,4493660787000,4277534387000)])
    check(db, """SELECT sum(mixed_slots),sum(flagged) FILTER(hour_start=21),
        sum(n) FILTER(hour_start=21) FROM hours""", [(417269,1844521,4500000)])
    check(db, """SELECT round(100*avg(flagged)/16,6) FROM fact WHERE city_id=3""", [(22.560108,)])
    check(db, """SELECT round(100*avg(flagged)/16,6) FROM fact WHERE day_key>='2024-06-19'""", [(18.568929,)])
    check(db, """WITH d AS (SELECT city_id,day_key,count(*)*16 slots,sum(flagged) flags FROM fact GROUP BY ALL),
        h AS (SELECT city_id,day_key,sum(n) slots,sum(flagged) flags FROM hours GROUP BY ALL)
        SELECT count(*) FROM d JOIN h USING(city_id,day_key,slots,flags)""", [(1620,)])
    print("BI daily/hourly parity OK, 1620 city-days, City 03 and fixed week OK")
    for day in ("2024-05-01","2024-06-18","2024-06-25"):
        verify(db, day)

