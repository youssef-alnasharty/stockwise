"""Small train-shaped partition tests. No external dataset or browser required."""
import json
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import duckdb

from stockwise import warehouse as wh

original_source = wh.source
A, B, C = "2024-01-01", "2024-01-02", "2024-01-03"
PROFILE = dict(n=3, days=3, pairs=1, stores=1, products=1, cities=1, start=A, end=C)


def make_file(path, query="SELECT * FROM fixture"):
    with duckdb.connect() as c:
        c.execute("""CREATE TABLE fixture AS SELECT
           0::BIGINT AS city_id, 1::BIGINT AS store_id, 2::BIGINT AS product_id,
           0::BIGINT AS management_group_id, 1::BIGINT AS first_category_id,
           2::BIGINT AS second_category_id, 3::BIGINT AS third_category_id,
           (DATE '2024-01-01'+i::INT)::VARCHAR AS dt, 4::DOUBLE AS sale_amount,
           list_transform(range(24),h->IF(h IN (5,6,21,22),1,0)::DOUBLE) AS hours_sale,
           2 AS stock_hour6_22_cnt,
           list_transform(range(24),h->IF(h IN (5,6,21,22),1,0)::BIGINT) AS hours_stock_status,
           1::DOUBLE AS discount,0 AS holiday_flag,1 AS activity_flag,0::DOUBLE AS precpt,
           24::DOUBLE AS avg_temperature,60::DOUBLE AS avg_humidity,1::DOUBLE AS avg_wind_level
           FROM range(3) t(i)""")
        c.sql(query).write_parquet(str(path))


def spec(path):
    return path, wh.sha(path), path.stat().st_size


class Warehouse(unittest.TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.home = Path(td.name)
        self.path = self.home / "train.parquet"
        make_file(self.path)
        self.enterContext(patch.object(wh, "PROFILE", PROFILE))
        self.src = self.enterContext(patch.object(wh, "source", return_value=spec(self.path)))

    def load(self, start=A, end=C, cutoff=C, **kwargs):
        return wh.execute(self.home, start=start, end=end, as_of=cutoff, **kwargs)

    def test_replay_backfill_rollback(self):
        initial = self.load(end=B, cutoff=B)
        final = self.load(C)
        for day in (C, B):
            other = self.load(day, day)
            self.assertEqual(other["hashes"], final["hashes"])
            self.assertEqual(other["data_version"], final["data_version"])
        with wh.connect(self.home) as c:
            self.assertEqual(c.sql("SELECT count(*),min(hour_start),max(hour_start),sum(status),sum(sold) FROM fct_pair_hour").fetchone(),
                             (48,6,21,6,6))
            self.assertFalse({"incoming", "raw", "fresh"} & {r[0] for r in c.sql("SHOW TABLES").fetchall()})
            self.assertEqual(c.sql("SELECT count(*) FROM mart_review").fetchone(), (0,))
        wh.execute(self.home, rollback=initial["run_id"])
        self.assertEqual(wh.current(self.home)["hashes"], initial["hashes"])

    def test_gap_future_and_lock(self):
        for args in [(B,C,C), (A,C,B), (B,A,B)]:
            with self.assertRaises(ValueError):
                self.load(*args)
        with wh.writer(self.home), self.assertRaisesRegex(RuntimeError, "busy"):
            self.load()
        with self.assertRaises(ValueError):
            wh.current(self.home)

    def test_bad_bytes_schema_duplicates_and_drift(self):
        good = self.load()
        self.path.write_bytes(b"bad bytes")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.load()
        for query, expected in [
            ("SELECT * EXCLUDE(avg_humidity) FROM fixture", "Schema"),
            ("SELECT * FROM fixture UNION ALL SELECT * FROM fixture WHERE dt='2024-01-02'", "duplicate"),
            ("SELECT * REPLACE(IF(dt='2024-01-02',5,1)::BIGINT AS store_id) FROM fixture", "membership"),
            ("SELECT * REPLACE(list_append(hours_sale[:23],NULL) AS hours_sale) FROM fixture", "invalid_lists"),
        ]:
            make_file(self.path, query)
            self.src.return_value = spec(self.path)
            with self.assertRaisesRegex(ValueError, expected):
                self.load()
        self.assertEqual(len(list((self.home/"quarantine").iterdir())), 5)
        self.assertEqual(wh.current(self.home)["snapshot"], good["snapshot"])

    def test_failure_before_commit_and_retry(self):
        good = self.load(end=B, cutoff=B)
        with patch.object(wh, "publish", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.load(C)
        self.assertEqual(wh.current(self.home)["snapshot"], good["snapshot"])
        self.assertEqual(self.load(C)["quality"]["pair_days"], 3)

    def test_hard_exit_after_stage(self):
        good = self.load(end=B, cutoff=B)
        program = """
import sys, os, json
from stockwise import warehouse as w
h = w.Path(sys.argv[1])
w.PROFILE = json.loads(sys.argv[2])
p = h / 'train.parquet'
w.source = lambda _: (p, w.sha(p), p.stat().st_size)
w.publish = lambda *args: os._exit(77)
w.execute(h, start='2024-01-03',end='2024-01-03',as_of='2024-01-03')
"""
        proc = subprocess.run([sys.executable, "-c", program, str(self.home), json.dumps(PROFILE)], cwd=wh.ROOT)
        self.assertEqual(proc.returncode, 77)
        self.assertEqual(wh.current(self.home)["snapshot"], good["snapshot"])
        self.assertEqual(self.load(C)["quality"]["pair_days"], 3)
        with wh.closing(sqlite3.connect(self.home / "ledger.sqlite")) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM runs WHERE status='interrupted'").fetchone(), (1,))

    def test_late_correction_and_no_future_leakage(self):
        good = self.load()
        query = """SELECT * FROM features_as_of(DATE '2024-01-02') ORDER BY observed_day"""
        with wh.connect(self.home) as c:
            before = c.sql(query).fetchall()
            self.assertEqual(len(before), 2)
            self.assertEqual(c.sql("SELECT max(observed_day) FROM features_as_of(DATE '2024-01-02')").fetchone()[0].isoformat(), B)
        corrected = self.home / "correction.parquet"
        replacement = """SELECT * REPLACE(48::DOUBLE AS sale_amount,
            list_transform(range(24),h->2::DOUBLE) AS hours_sale,16 AS stock_hour6_22_cnt,
            list_transform(range(24),h->1::BIGINT) AS hours_stock_status,
            0::DOUBLE AS discount,35::DOUBLE AS avg_temperature,1 AS holiday_flag,
            0 AS activity_flag) FROM fixture WHERE dt='2024-01-03'"""
        make_file(corrected, replacement)
        self.src.return_value = spec(corrected)
        revised = self.load(C,C,correction=C)
        self.assertNotEqual(revised["data_version"], good["data_version"])
        self.assertEqual(wh.current(self.home)["invalidations"][0]["event_day"], C)
        with wh.connect(self.home) as c:
            self.assertEqual(before, c.sql(query).fetchall())
            self.assertEqual(c.sql("SELECT sum(flagged) FROM mart_city_hour").fetchone(), (20,))
        make_file(self.path, "SELECT * FROM fixture WHERE dt<'2024-01-03' UNION ALL "+replacement)
        self.src.return_value = spec(self.path)
        rebuilt = wh.execute(self.home/"new", start=A,end=C,as_of=C)
        self.assertEqual(rebuilt["hashes"], revised["hashes"])
        with wh.connect(self.home, good["run_id"]) as c:
            self.assertEqual(c.sql("SELECT sum(flagged) FROM mart_city_hour").fetchone(), (6,))

    def test_tampered_partition_rejected(self):
        self.load()
        path = self.home / wh.current(self.home)["days"][A]["path"]
        path.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "integrity"):
            wh.connect(self.home)


    def test_registered_correction_is_train_only(self):
        base = self.load()
        path = self.home / "update.parquet"
        make_file(path, "SELECT * REPLACE(0.5::DOUBLE AS discount) FROM fixture WHERE dt='2024-01-02'")
        key = wh.sha(path)
        dest = self.home / "data/corrections" / key / "train.parquet"
        dest.parent.mkdir(parents=True)
        path.rename(dest)
        registry = self.home / "config/train_corrections.json"
        registry.parent.mkdir()
        entry = {"split":"train","sha256":key,"bytes":dest.stat().st_size}
        registry.write_text(json.dumps({B:entry}))
        # Only redirect the correction registry and its data, not the SQL or code digest.
        real_source = original_source
        def registered(day):
            with patch.object(wh, "ROOT", self.home):
                return real_source(day)
        self.src.side_effect = registered
        revised = self.load(B,B,correction=B)
        self.assertNotEqual(base["data_version"], revised["data_version"])
        self.assertEqual(wh.current(self.home)["days"][B]["source"], key)
        dest.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.load(B,B,correction=B)
        self.assertEqual(wh.current(self.home)["snapshot"], revised["snapshot"])

    def test_manifest_tampering(self):
        good = self.load()
        (self.home/good["snapshot"]/"manifest.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"Manifest"):
            wh.current(self.home)




    def test_stale_artifact_and_watermark(self):
        from tools.warehouse_status import inspect
        good = self.load(end=B,cutoff=B)
        self.assertEqual(inspect(self.home,good["data_version"],B)["snapshot"],good["snapshot"])
        with self.assertRaisesRegex(ValueError,"cutoff"):
            inspect(self.home,required_cutoff=C)
        self.load(C)
        with self.assertRaisesRegex(ValueError,"Stale"):
            inspect(self.home,good["data_version"])

    def test_cli_fails_closed_before_input_scan(self):
        result = subprocess.run([sys.executable,"-m","stockwise.warehouse","--warehouse","../outside",
                                 "--from",A,"--to",C,"--as-of",C], capture_output=True,text=True,cwd=wh.ROOT)
        self.assertNotEqual(result.returncode,0)
        self.assertIn("warehouse name",result.stderr)


    def test_corrected_day_rebuilds_review_and_grid(self):
        last, changed = "2024-02-04", "2024-02-02"
        panel = """SELECT fixture.* REPLACE(
            (DATE '2024-01-01'+i::INT)::VARCHAR AS dt,
            IF(i>=33,16,0) AS stock_hour6_22_cnt,
            list_transform(range(24), h->IF(i>=33 AND h BETWEEN 6 AND 21,1,0)::BIGINT)
              AS hours_stock_status)
            FROM fixture CROSS JOIN range(35) t(i) WHERE dt='2024-01-01'"""
        make_file(self.path, panel)
        self.src.return_value = spec(self.path)
        with patch.object(wh,"PROFILE",dict(PROFILE,n=35,days=35,end=last)):
            base = self.load(A,last,last)
            self.assertEqual(base["quality"]["alerts"],0)
            update = self.home/"corrected.parquet"
            make_file(update,"SELECT * FROM ("+panel.replace("i>=33","i>=32")+
                      ") WHERE dt='2024-02-02'")
            self.src.return_value = spec(update)
            result = self.load(changed,changed,last,correction=changed)
            self.assertEqual(result["quality"]["alerts"],1)
            for key in ("mart_review","mart_sensitivity","mart_city_hour"):
                self.assertNotEqual(base["hashes"][key],result["hashes"][key])
            make_file(self.path,panel.replace("i>=33","i>=32"))
            self.src.return_value = spec(self.path)
            full = wh.execute(self.home/"correctedFull",start=A,end=last,as_of=last)
            self.assertEqual(result["hashes"],full["hashes"])

