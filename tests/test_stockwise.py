"""Small, deliberately synthetic cases. These do not require the source download."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import duckdb

from stockwise.pipeline import prepare, reconcile
from stockwise.quality import audit, sql_file
from stockwise.source import ROOT, fetch, sha, verify

SMALL = {
    "n": 2,
    "days": 2,
    "pairs": 1,
    "cities": 1,
    "stores": 1,
    "products": 1,
    "start": "2024-01-01",
    "end": "2024-01-02",
}


class Contract(unittest.TestCase):
    def setUp(self):
        self.c = duckdb.connect(config={"threads": 1})
        self.addCleanup(self.c.close)
        # status at 05,06,21,22. Only 06 and 21 enter the window.
        self.c.execute("""
        CREATE TABLE raw AS SELECT
        0::BIGINT AS city_id,1::BIGINT AS store_id,0::BIGINT AS management_group_id,
        0::BIGINT AS first_category_id,0::BIGINT AS second_category_id,1::BIGINT AS third_category_id,
        2::BIGINT AS product_id, '2024-01-0'||i AS dt, 3::DOUBLE AS sale_amount,
        list_transform(range(24),h->IF(h IN (5,6,22),1,0)::DOUBLE) AS hours_sale,
        IF(i=1,2,0) AS stock_hour6_22_cnt,
        list_transform(range(24),h->IF(i=1 AND h IN (5,6,21,22),1,0)::BIGINT) AS hours_stock_status,
        IF(i=1,0,1.02)::DOUBLE AS discount,0 AS holiday_flag,1 AS activity_flag,
        0::DOUBLE AS precpt,24::DOUBLE AS avg_temperature,60::DOUBLE AS avg_humidity,
        1::DOUBLE AS avg_wind_level FROM range(1,3) t(i)
        """)

    def fail_case(self, query, key):
        self.c.execute(query)
        with self.assertRaisesRegex(ValueError, key):
            audit(self.c, SMALL)

    def test_window_and_reconciliation(self):
        q = audit(self.c, SMALL)
        self.assertEqual((q["affected"], q["flagged"]), (1, 2))
        self.assertEqual((q["discount_zero"], q["discount_above_one"]), (1, 1))
        prepare(self.c)
        extra = reconcile(self.c, q)
        self.assertEqual((extra["slots"], extra["mixed_slots"]), (32, 1))
        self.assertEqual(
            self.c.sql(
                "SELECT hour_start FROM hourly WHERE flagged>0 ORDER BY 1"
            ).fetchall(),
            [(6,), (21,)],
        )
        self.c.execute("DELETE FROM hourly WHERE hour_start=21")
        with self.assertRaisesRegex(ValueError, "reconciliation"):
            reconcile(self.c, q)

    def test_null(self):
        self.fail_case("UPDATE raw SET discount=NULL", "Nulls")

    def test_nested_null(self):
        self.fail_case(
            "UPDATE raw SET hours_sale=list_append(hours_sale[1:23],NULL)",
            "invalid_lists",
        )

    def test_short_hour_vector(self):
        self.fail_case(
            "UPDATE raw SET hours_stock_status=hours_stock_status[1:23]",
            "invalid_lists",
        )

    def test_schema_drift(self):
        self.fail_case("ALTER TABLE raw DROP COLUMN avg_humidity", "Schema")

    def test_repeated_key(self):
        self.fail_case("INSERT INTO raw FROM raw LIMIT 1", "duplicate_keys")

    def test_incomplete_series(self):
        self.fail_case("DELETE FROM raw WHERE stock_hour6_22_cnt=0", "short_series")

    def test_date(self):
        self.fail_case("UPDATE raw SET dt='2024-02-30'", "invalid_dates")

    def test_count_mismatch(self):
        self.fail_case("UPDATE raw SET stock_hour6_22_cnt=1", "status_mismatch")

    def test_sales_mismatch(self):
        self.fail_case("UPDATE raw SET sale_amount=2", "sales_mismatch")

    def test_status_domain(self):
        self.fail_case(
            "UPDATE raw SET hours_stock_status=list_append(hours_stock_status[1:23],2)",
            "invalid_flags",
        )

    def test_store_mapping(self):
        self.fail_case(
            "UPDATE raw SET city_id=9 WHERE stock_hour6_22_cnt=2", "ambiguous_stores"
        )

    def test_product_mapping(self):
        self.fail_case(
            "UPDATE raw SET first_category_id=9 WHERE stock_hour6_22_cnt=2",
            "ambiguous_products",
        )

    def test_nonfinite(self):
        self.fail_case("UPDATE raw SET sale_amount='nan'", "invalid_sales")

    def test_queue_thresholds_and_peer_base(self):
        self.c.execute("""
        CREATE TABLE daily AS
        WITH d AS (SELECT s AS store_id, 5 AS city_id, 3 AS product_id, DATE '2024-06-25'-a::INT AS day_key,
          CASE WHEN a>=7 THEN 0 WHEN s=1 THEN 16 WHEN s=2 AND a<3 THEN IF(a=0,6,5)
               WHEN s=3 AND a<2 THEN 15 WHEN s=4 AND a<3 THEN 5 ELSE 0 END AS flagged,
          IF(s=5,0,1) AS window_sales_norm
          FROM range(1,6) x(s), range(35) y(a))
        SELECT *,(flagged>0)::INT AS affected,(flagged=16)::INT AS full_window FROM d""")
        self.c.execute(sql_file("04_review.sql"))
        got = self.c.sql(
            "SELECT store_id,delta_h,sku_stores,sku_stores_full,review_step FROM review ORDER BY 1"
        ).fetchall()
        self.assertEqual(
            got, [(1, 112, 5, 1, "Check listing"), (2, 16, 5, 1, "Check replenishment")]
        )


class Release(unittest.TestCase):
    def test_reject_corrupt_existing(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "train.parquet"
            path.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                fetch(path)
            self.assertEqual(path.read_bytes(), b"wrong")

    def test_bad_digest(self):
        with (
            TemporaryDirectory() as d,
            patch("stockwise.source.TRAIN", {"bytes": 5, "sha256": "bad"}),
        ):
            path = Path(d) / "train.parquet"
            path.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                verify(path)

    def test_release_hashes(self):
        folder = ROOT / "evidence"
        m = json.loads((folder / "manifest.json").read_text())
        self.assertEqual(m["split"], "train")
        for file, digest in m["files"].items():
            if file != "StockWise.html":  # regenerated and checked by pipeline.compare
                self.assertEqual(sha(folder / file), digest, file)

    def test_queue_trace(self):
        with (ROOT / "evidence/review.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        for r in rows:
            seq = list(map(int, r["trace_14"].split(",")))
            self.assertEqual(len(seq), 14)
            self.assertEqual(sum(seq[:7]), int(r["prior_h"]))
            self.assertEqual(sum(seq[7:]), int(r["current_h"]))
            self.assertEqual(sum(seq[7:]) - sum(seq[:7]), int(r["delta_h"]))
            self.assertGreaterEqual(int(r["active_clear_28"]), 4)
            self.assertGreaterEqual(int(r["delta_h"]), 16)
            self.assertGreaterEqual(int(r["affected_days"]), 3)
