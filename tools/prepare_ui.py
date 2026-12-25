"""Regenerate the read-only UI snapshot from the locked training data. No network."""

import csv
import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "evidence"
OUT = ROOT / "frontend/src/generated"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    with (REF / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build():
    src = ROOT / "data/raw/train.parquet"
    lock = json.loads((ROOT / "source.lock.json").read_text())
    ref = json.loads((REF / "manifest.json").read_text())
    require(
        digest(src) == lock["files"]["train"]["sha256"] == ref["input_sha256"],
        "Unexpected input",
    )
    for name, checksum in ref["files"].items():
        require(digest((ROOT / "build" if name == "StockWise.html" else REF) / name) == checksum, f"Modified reference {name}")
    with duckdb.connect(config={"threads": 4, "memory_limit": "2200MB"}) as c:
        c.read_parquet(str(src)).create_view("raw")
        c.execute("""
          CREATE TEMP TABLE recent AS
          SELECT city_id,store_id,product_id, first_category_id,
                 DATE '2024-06-25'-dt::DATE AS age_days,
                 stock_hour6_22_cnt AS flags,
                 list_sum(hours_sale[7:22])::DECIMAL(14,6) AS qty
          FROM raw WHERE dt BETWEEN '2024-05-22' AND '2024-06-25'
        """)
        rows = c.sql("""
          SELECT city_id,store_id,product_id,first_category_id,
            string_agg(chr(65+flags),' ' ORDER BY age_days DESC) FILTER(age_days<14),
            sum(qty) FILTER(age_days BETWEEN 7 AND 13),
            sum(qty) FILTER(age_days<7),
            countif(age_days>=7 AND flags=0 AND qty>0),
            count(DISTINCT age_days), count(*)
          FROM recent GROUP BY ALL ORDER BY store_id,product_id
        """).fetchall()
        # Compare fixed rules on the same paired, rolling one-day targets.
        # Integer millionths x7 keep all aggregates exact until division.
        scores = c.sql("""
        WITH x AS (
          SELECT *, CAST(qty*1000000 AS BIGINT) AS y FROM recent
        ), history AS (
          SELECT city_id,age_days,flags,y*7 AS truth,7*lag(y,7) OVER w AS week,
                 sum(y) OVER (w ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS rolling,
                 count(y) OVER (w ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING) AS seen
          FROM x WINDOW w AS (PARTITION BY store_id,product_id ORDER BY age_days DESC)
        )
        SELECT city_id,20-age_days AS day_idx, (flags=0)::INT AS clear_day,count(*),
            sum(truth),sum(abs(week-truth)),sum(week-truth),
            sum(abs(rolling-truth)),sum(rolling-truth)
        FROM history WHERE age_days BETWEEN 0 AND 20 AND seen=7
        GROUP BY ALL ORDER BY 1,2,3
        """).fetchall()
    require(
        len(rows) == 50000 and all(x[-2:] == (35, 35) for x in rows),
        "Incomplete recent windows",
    )
    require(sum(x[3] for x in scores) == 1050000, "Rolling coverage")
    require(all(abs(n) < 2**53 for row in scores for n in row), "JS unsafe number")
    cases = {(int(q["store_id"]), int(q["product_id"])): q for q in read("review.csv")}
    pairs = []
    rising = chronic = both = 0
    for city, store, sku, cat, trace, prev, current, clear, _, _ in rows:
        series = [ord(v) - 65 for v in trace.split()]
        a = sum(series[:7])
        b = sum(series[7:])
        first = b - a >= 16 and clear >= 4 and sum(v > 0 for v in series[7:]) >= 3
        second = all(
            sum(v >= 8 for v in part) >= 5 for part in [series[:7], series[7:]]
        )
        rising += first
        chronic += second
        both += first and second
        q = cases.get((store, sku))
        if q:
            require(
                first
                and a == int(q["prior_h"])
                and b == int(q["current_h"])
                and current == Decimal(q["recent_sales_norm"]),
                "v1 shortlist mismatch",
            )
        pairs.append(
            [
                city,
                store,
                sku,
                cat,
                trace.replace(" ", ""),
                float(prev),
                float(current),
                clear,
                int(bool(q)),
            ]
        )
    require(rising == 8271 and sum(x[-1] for x in pairs) == 173, "Priority coverage")
    daily = [
        [
            int(r["city_id"]),
            r["day_key"],
            int(r["n"]),
            int(r["flagged"]),
            int(r["affected"]),
            int(r["full_window"]),
            float(r["sales_norm"]),
            float(r["window_sales_norm"]),
        ]
        for r in read("city_day.csv")
    ]
    hourly = {}
    for r in read("city_hour.csv"):
        age = (date(2024, 6, 25) - date.fromisoformat(r["day_key"])).days
        for period in (7, 28, 90):
            if age >= period:
                continue
            key = (int(r["city_id"]), period, int(r["hour_start"]))
            v = hourly.setdefault(key, [0, 0, 0])
            for j, k in enumerate(["n", "flagged", "mixed_slots"]):
                v[j] += int(r[k])
    snap = {
        "pairs": pairs,
        "days": daily,
        "hours": [[*k, *v] for k, v in sorted(hourly.items())],
        "scores": scores,
    }
    OUT.mkdir(exist_ok=True, parents=True)
    target = OUT / "snapshot.json"
    target.write_bytes(json.dumps(snap, separators=(",", ":")).encode())
    manifest = {
        "revision": ref["revision"],
        "input_sha256": ref["input_sha256"],
        "split": "train",
        "cutoff": "2024-06-25",
        "snapshot_sha256": digest(target),
        "pairs": len(pairs),
        "rising": rising,
        "persistent": chronic,
        "overlap": both,
        "either": rising + chronic - both,
        "reference_shortlist": len(cases),
        "rolling_pair_days": sum(x[3] for x in scores),
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", newline="\n"
    )
    print(manifest)


if __name__ == "__main__":
    build()
