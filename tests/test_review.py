import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import duckdb

from stockwise.review import calculate, release

END = date(2024, 6, 18)
CLEAR = [0] * 7


class WeeklyTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect(config={"threads": 2})
        self.addCleanup(self.db.close)
        self.db.execute("""CREATE TABLE raw(city_id INT, store_id INT, product_id INT,
                        dt DATE, stock_hour6_22_cnt INT, hours_sale DOUBLE[])""")

    def pair(self, store=1, sku=1, prior=CLEAR, current=CLEAR, active=4):
        self.db.execute("""
            INSERT INTO raw SELECT 0, ?, ?, ?::DATE - 34 + i::INT,
                list_extract(?, i+1), list_transform(range(24),
                h -> if(h=22 OR (h=6 AND (i<? OR i>=28)),1.0,0.0))
            FROM range(35) t(i)
        """, [store, sku, END, [0]*21 + prior + current, active])

    def test_boundary_active_history_and_hours(self):
        for i, (seq, active) in enumerate([
            ([8,7,1,0,0,0,0], 4), ([8,7,1,0,0,0,0], 3),
            ([8,8,0,0,0,0,0], 4), ([7,7,1,0,0,0,0], 4)
        ]):
            self.pair(i, current=seq, active=active)
        calculate(self.db, END, 4)
        self.assertEqual(self.db.sql("select store_id,active_clear_28,recent_sales_norm from weekly where rising").fetchall(), [(0,4,7)])

    def test_all_clear_and_both_empty(self):
        self.pair()
        calculate(self.db, END, 1)
        self.assertEqual(self.db.sql("select count(*) from sensitivity where jaccard is null and top_union=0 and distinct_alerts=0").fetchone(), (18,))

    def test_full_overlap_and_peers(self):
        self.pair(prior=[8]*5+[0,0], current=[16]*7)
        self.pair(2, prior=[16]*7, current=[16]*7)
        self.pair(3, prior=[8]*4+[0]*3, current=[8]*5+[0]*2)
        calculate(self.db, END, 3)
        self.assertEqual(self.db.sql("select both_rules,persistent,listing_check,sku_stores,sku_stores_full from weekly order by store_id").fetchall(),
                         [(True,True,True,3,2),(False,True,True,3,2),(False,False,False,3,2)])
        self.assertEqual(self.db.sql("select distinct overlap_count,distinct_alerts from sensitivity where min_days=3 and extra_h=16").fetchall(), [(1,2)])

    def test_ties_and_future_mutation(self):
        for store in range(6,0,-1):
            for sku in (2,1):
                self.pair(store, sku, current=[8]*3+[0]*4)
        self.db.execute("insert into raw select 1,99,1,?,16,[1.0]", [END+timedelta(days=1)])

        def snapshot():
            calculate(self.db, END, 12)
            return [self.db.sql(f"select * from {t} order by all").fetchall()
                    for t in ("weekly","sensitivity")]

        before = snapshot()
        self.db.execute("update raw set city_id=9, product_id=2, hours_sale=[], stock_hour6_22_cnt=0 where dt>?", [END])
        self.assertEqual(before, snapshot())
        self.assertEqual(self.db.sql("select count(*),max(store_id) from weekly where shortlisted").fetchone(), (10,5))
        self.assertEqual(self.db.sql("select distinct min_days,top_intersection,top_union,jaccard from sensitivity where extra_h=24 order by min_days").fetchall(), [(2,10,10,1.0),(3,10,10,1.0),(5,0,10,0.0)])

    def test_missing_duplicate_and_corrupt(self):
        self.pair()
        for change in ["delete from raw where dt=?", "update raw set dt=dt-1 where dt=?",
                       "insert into raw select * from raw where dt=?",
                       "update raw set stock_hour6_22_cnt=17 where dt=?"]:
            with self.subTest(change=change):
                self.db.begin()
                self.db.execute(change, [END])
                with self.assertRaisesRegex(ValueError, "35 distinct"):
                    calculate(self.db, END, 1)
                self.db.rollback()

    def test_cutoff_and_bad_source(self):
        for day in (date(2024,4,30), date(2024,6,26)):
            with self.assertRaises(ValueError):
                release(day)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.parquet"
            path.write_bytes(b"corrupt")
            with patch("stockwise.review.RAW", path), self.assertRaisesRegex(ValueError, "Input mismatch"):
                release(END)

