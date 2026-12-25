import csv
import json
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

import duckdb

from .quality import audit, one, sql_file
from .source import LOCK, RAW, ROOT, TRAIN, sha, verify

TABLES = {
    "calendar": "day_key",
    "stores": "store_id",
    "products": "product_id",
    "city_day": "city_id,day_key",
    "city_hour": "city_id,day_key,hour_start",
    "store_summary": "city_id,store_id",
    "categories": "city_id,management_group_id,first_category_id",
    "context": "city_id,price_band,holiday_flag,activity_flag,rain_flag,weekday_iso",
    "review": "delta_h DESC,current_h DESC,store_id,product_id",
}
BUILD = ROOT / "build"


def connect(src=RAW):
    c = duckdb.connect(config={"threads": 4, "memory_limit": "2300MB"})
    c.read_parquet(str(src)).create_view("raw")
    return c


def prepare(c):
    for filename in ("02_daily.sql", "03_exports.sql", "04_review.sql"):
        c.execute(sql_file(filename))
    c.execute("CREATE TEMP TABLE hourly AS SELECT * FROM city_hour")


def reconcile(c, q):
    for tbl in ["city_day", "store_summary", "categories", "context"]:
        got = c.execute(
            f"SELECT sum(n),sum(flagged),sum(affected),sum(sales_norm) FROM {tbl}"
        ).fetchone()
        if got != (q["n"], q["flagged"], q["affected"], Decimal(q["observed_norm"])):
            raise ValueError(f"{tbl}: totals do not reconcile")
    diff = c.execute("""
      WITH h AS (SELECT city_id,day_key,sum(n) AS slots,sum(flagged) AS flags,
                 sum(sales_norm) AS sold, count(DISTINCT hour_start) AS hrs
                 FROM hourly GROUP BY 1,2)
      SELECT count(*) FROM h FULL JOIN city_day d USING (city_id,day_key)
      WHERE hrs IS DISTINCT FROM 16 OR slots IS DISTINCT FROM 16*n
      OR flags IS DISTINCT FROM flagged OR sold IS DISTINCT FROM window_sales_norm
    """).fetchone()[0]
    if diff:
        raise ValueError(f"Hourly reconciliation failed in {diff} city-days")
    return one(
        c,
        """SELECT sum(n) AS slots, sum(mixed_slots) AS mixed_slots,
        (SELECT count(*) FROM candidates) AS eligible_pairs,
        (SELECT count(*) FROM review) AS shortlisted_pairs FROM hourly""",
    )


def dump(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )


def render(stage):
    def read(table):
        with (stage / (table + ".csv")).open(encoding="utf-8") as f:
            return list(csv.DictReader(f))

    days = [
        [
            int(x["city_id"]),
            x["day_key"],
            int(x["n"]),
            int(x["flagged"]),
            int(x["affected"]),
            int(x["full_window"]),
            float(x["sales_norm"]),
        ]
        for x in read("city_day")
    ]
    # Store just the 16 counts per city-day. The denominator is the daily pair count.
    slots = {
        (int(x["city_id"]), x["day_key"], int(x["hour_start"])): int(x["flagged"])
        for x in read("city_hour")
    }
    for row in days:
        row.append([slots[row[0], row[1], h] for h in range(6, 22)])
    data = json.dumps(
        {"days": days, "queue": read("review")}, separators=(",", ":")
    ).replace("<", r"\u003c")
    tpl = (ROOT / "bi/dashboard.html").read_text(encoding="utf-8")
    (stage / "StockWise.html").write_text(
        tpl.replace('"__PAYLOAD__"', data), encoding="utf-8", newline="\n"
    )


def run():
    verify(RAW)
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as folder, connect() as c:
        stage = Path(folder)
        q = audit(c)
        print("Train passed input checks.", flush=True)
        prepare(c)
        q.update(reconcile(c, q))
        dump(stage / "quality.json", q)
        for tbl, order in TABLES.items():
            src = "hourly" if tbl == "city_hour" else tbl
            rows = c.execute(f"SELECT * FROM {src} ORDER BY {order}")
            with (stage / f"{tbl}.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow([d[0] for d in rows.description])
                w.writerows(rows.fetchall())
        render(stage)
        manifest = {
            "dataset": LOCK["dataset"],
            "revision": LOCK["revision"],
            "input_sha256": TRAIN["sha256"],
            "split": "train",
            "duckdb": duckdb.__version__,
            "python": ".".join(map(str, sys.version_info[:2])),
            "files": {x.name: sha(x) for x in stage.iterdir()},
        }
        dump(stage / "manifest.json", manifest)
        # Publish the manifest last. A reader must check the hashes before consuming.
        for name in [*manifest["files"], "manifest.json"]:
            (stage / name).replace(BUILD / name)
    print(f"Published verified train results in {BUILD}")


def compare():
    ref = json.loads((ROOT / "evidence/manifest.json").read_text())
    if ref["input_sha256"] != TRAIN["sha256"] or ref["split"] != "train":
        raise ValueError("Unexpected reference data")
    for name, digest in ref["files"].items():
        if (name != "StockWise.html" and sha(ROOT / "evidence" / name) != digest) or sha(BUILD / name) != digest:
            raise ValueError(
                f"Reference differs: {name}. Inspect before updating evidence."
            )
    if json.loads((BUILD / "manifest.json").read_text())["files"] != ref["files"]:
        raise ValueError("Output manifest changed")
    print("All generated outputs match the reference snapshot.")
