"""Read-only reconciliation against approved releases. Write only to a fresh QA directory."""
import argparse
import csv
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stockwise import warehouse as wh
from stockwise.pipeline import TABLES, reconcile, render
from stockwise.review import ORDER
from stockwise.quality import audit, sql_file
from stockwise.source import sha


def match(actual, expected):
    if actual != expected:
        raise ValueError(f"Mismatch: {actual} vs {expected}")


def verify(home, out):
    m = wh.current(home)
    reference = json.loads((ROOT / "config/warehouse.json").read_text())
    match(m["data_version"], reference["public_version"])
    match(m["hashes"], reference["hashes"])
    match(len(m["days"]), 90)
    match({p["source"] for p in m["days"].values()}, {wh.TRAIN["sha256"]})
    out.mkdir(parents=True, exist_ok=False)
    evidence = json.loads((ROOT/"evidence/manifest.json").read_text())
    results = dict(data_version=m["data_version"], quality=m["quality"], files={})
    with wh.connect(home, m["snapshot"]) as c:
        c.execute("""CREATE TEMP VIEW raw AS SELECT city_id,store_id,management_group_id,
            first_category_id,second_category_id,third_category_id,product_id,
            day_key::VARCHAR AS dt,sale_amount,hours_sale,flagged AS stock_hour6_22_cnt,
            hours_stock_status,discount,precpt,avg_temperature,avg_humidity,avg_wind_level,
            activity_flag,holiday_flag FROM parts""")
        c.execute("CREATE TEMP VIEW daily AS SELECT * FROM parts")
        c.execute(sql_file("03_exports.sql"))
        c.execute(sql_file("04_review.sql"))
        c.execute("CREATE TEMP VIEW hourly AS SELECT * FROM mart_city_hour")
        q = audit(c)
        q.update(reconcile(c, q))
        wh.dump(out/"quality.json", q)
        aliases = dict(city_day="mart_city_day", city_hour="mart_city_hour",
                       calendar="dim_date", products="dim_product", stores="dim_store")
        for name, order in TABLES.items():
            cur = c.execute(f"SELECT * FROM {aliases.get(name,name)} ORDER BY {order}")
            with (out/f"{name}.csv").open("w", newline="", encoding="utf8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow([d[0] for d in cur.description])
                w.writerows(cur.fetchall())
        render(out)
        for name, ref in evidence["files"].items():
            match(sha(out/name), ref)
            results["files"][name] = ref
        for day in ("2024-05-01","2024-06-18","2024-06-25"):
            folder = out/"v2.1"/day
            folder.mkdir(parents=True)
            if day == max(m["days"]):
                week, grid = "mart_review","mart_sensitivity"
            else:
                wh.weekly(c, day)
                week, grid = "weekly","sensitivity"
            for name, query in {
                "weekly": f"SELECT * FROM {week} ORDER BY {ORDER}",
                "shortlist": f"SELECT * FROM {week} WHERE shortlisted ORDER BY {ORDER}",
                "sensitivity": f"SELECT * FROM {grid} ORDER BY scope_id,min_days,extra_h",
            }.items():
                file = folder/f"{name}.csv"
                c.sql(query).write_csv(str(file), header=True)
                ref = ROOT/"build/v2.1"/day
                expected = json.loads((ref/"manifest.json").read_text())["files"][file.name]
                match(sha(file), expected)
                match(sha(ref/file.name), expected)
                results["files"][file.relative_to(out).as_posix()] = expected
        fact = out/"FactDaily.parquet"
        c.sql("SELECT * FROM bi_daily").write_parquet(str(fact), compression="snappy")
        c.execute("CREATE TEMP VIEW approved AS FROM read_parquet(" + wh.literal(ROOT/"build/FactDaily.parquet") + ")")
        c.execute("CREATE TEMP VIEW rebuilt AS FROM read_parquet(" + wh.literal(fact) + ")")
        match(c.sql("DESCRIBE approved").fetchall(), c.sql("DESCRIBE rebuilt").fetchall())
        with tempfile.TemporaryDirectory(dir=out) as scratch:
            def ordered(table):
                return wh.sorted_hash(c, f"SELECT * FROM {table} ORDER BY day_key,store_id,product_id", Path(scratch))
            results["scalar_sorted_sha256"] = ordered("rebuilt")
            match(ordered("approved"), results["scalar_sorted_sha256"])
        results["as_of"] = {}
        for cutoff in ("2024-06-04","2024-06-11","2024-06-18"):
            n, last, future = c.execute("""SELECT count(*),max(observed_day)::VARCHAR,
                countif(assumed_available_at > $d::DATE + INTERVAL 1 DAY)
                FROM features_as_of($d)""", {"d":cutoff}).fetchone()
            match((last,future), (cutoff,0))
            match(n, len([d for d in m["days"] if d <= cutoff])*50000)
            results["as_of"][cutoff] = dict(rows=n, later=future)
        results["sku751"] = c.sql("""SELECT prior_h,current_h,sku_stores_full FROM mart_review
                                     WHERE store_id=636 AND product_id=751""").fetchone()
        match(results["sku751"], (3,112,4))
        results["hourly"] = c.sql("""SELECT count(*),sum(status),sum(sold)::VARCHAR,
                        countif(status=1 AND sold>0) FROM fct_pair_hour""").fetchone()
        match(results["hourly"],(72000000,14311536,"4277534.387000",417269))
    wh.dump(out/"parity.json",results)
    print(json.dumps(results,indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--warehouse", default="warehouse")
    cli.add_argument("--out", default="parity")
    a = cli.parse_args()
    if not all(x.isalnum() for x in (a.warehouse,a.out)):
        cli.error("Use alphanumeric directory names")
    verify(wh.HOME.parent/a.warehouse, wh.HOME.parent/a.out)

