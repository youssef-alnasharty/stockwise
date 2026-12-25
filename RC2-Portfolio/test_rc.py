import tempfile, unittest
from unittest.mock import patch
import job, launch
from rehearse import *


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        WORK.mkdir(parents=True, exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(dir=WORK)
        cls.folder = Path(cls.tmp.name)
        cls.setup = synth(cls.folder)
        cls.valid = fixture(cls.folder / "ok.parquet")

    @classmethod
    def tearDownClass(cls):
        WORK.mkdir(parents=True, exist_ok=True)
        cls.tmp.cleanup()

    def reject(self, sql, msg, days=15):
        p = self.folder / (self._testMethodName + ".parquet")
        s = fixture(p, sql, days)
        with self.assertRaisesRegex(ValueError, msg):
            read(*s, 42, self.setup[0])

    def test_schema(self):
        self.reject("select * exclude(discount) from raw", "schema")

    def test_type(self):
        self.reject("select * replace(city_id::int AS city_id) from raw", "schema")

    def test_null(self):
        self.reject("select * replace(null::double AS discount) from raw", "null")

    def test_duplicate(self):
        self.reject(
            "select * from raw union all select * from raw limit 901", "duplicates"
        )

    def test_incomplete(self):
        self.reject("select * from raw offset 1", "missing rows")

    def test_missing_key(self):
        self.reject("select * from raw where store_id>0", "key")

    def test_hierarchy(self):
        self.reject("select * replace(city_id+1 AS city_id) from raw", "hierarchy")

    def test_invalid_date(self):
        self.reject("select * replace('2024-02-30' AS dt) from raw", "invalid_dates")

    def test_gap(self):
        self.reject("select * from raw where dt!='2024-05-15'", "calendar")

    def test_overlap(self):
        self.reject("select * replace('2024-03-28' AS dt) from raw", "calendar")

    def test_short(self):
        self.reject("select * from raw", "calendar", 6)

    def test_hour_count(self):
        self.reject(
            "select * replace(hours_sale[1:23] AS hours_sale) from raw", "invalid_lists"
        )

    def test_hour_total(self):
        self.reject(
            "select * replace(sale_amount+1 AS sale_amount) from raw", "sales_mismatch"
        )

    def test_flags(self):
        self.reject(
            "select * replace(3::int AS stock_hour6_22_cnt) from raw", "status_mismatch"
        )

    def test_binary(self):
        self.reject(
            "select * replace([2::bigint]||hours_stock_status[2:24] AS hours_stock_status) from raw",
            "invalid_flags",
        )

    def test_nonfinite(self):
        self.reject(
            "select * replace('nan'::double AS discount) from raw", "invalid_context"
        )

    def test_negative(self):
        self.reject(
            "select * replace(-1::double AS sale_amount) from raw", "invalid_sales"
        )

    def fail_job(self, stage, exception, source=None, setup=None, post=lambda: None):
        path = self.folder / self._testMethodName
        with self.assertRaises(exception):
            once(
                path,
                "TEST",
                setup or (lambda: self.setup),
                source or (lambda: self.valid),
                post=post,
            )
        self.assertEqual(
            json.loads((path / "failure.json").read_text())["stage"], stage
        )
        self.assertFalse((path / "complete.json").exists())
        with self.assertRaises(FileExistsError):
            once(path, "TEST", lambda: self.fail(), lambda: self.fail())

    def test_checksum_and_duplicate(self):
        p, s = self.valid
        self.fail_job(
            "data contract", ValueError, lambda: (p, dict(s, sha256="0" * 64))
        )

    def test_size(self):
        p, s = self.valid
        with self.assertRaises(ValueError):
            verify(p, dict(s, bytes=1))

    def test_invalid_artifact(self):
        meta, h, _ = self.setup
        m = dict(
            cut=len(h),
            params=params(),
            keys=hashlib.sha256(meta.tobytes()).hexdigest(),
            history=hashlib.sha256(h.tobytes()).hexdigest(),
            sha256="0" * 64,
        )
        self.fail_job(
            "history and artifact",
            ValueError,
            lambda: self.fail(),
            lambda: load_model(meta, h, self.folder / "tiny.txt", m),
        )

    def test_interrupt(self):
        with patch("forecast.issue", side_effect=KeyboardInterrupt):
            self.fail_job("forecast", KeyboardInterrupt)

    def test_model_error(self):
        with patch("forecast.issue", side_effect=RuntimeError):
            self.fail_job("forecast", RuntimeError)

    def test_missing_predictions(self):
        with patch("forecast.issue", return_value=np.zeros((4, 59))):
            self.fail_job("forecast", ValueError)

    def test_inf_before_clipping(self):
        with patch.object(self.setup[2], "predict", return_value=np.full(60, -np.inf)):
            self.fail_job("forecast", ValueError)

    def test_seal_index(self):
        def alter():
            (self.folder / self._testMethodName / "issues.json").write_text("{}")

        self.fail_job("verification", ValueError, post=alter)

    def test_nan_predictions(self):
        with patch("forecast.issue", return_value=np.full((4, 60), np.nan)):
            self.fail_job("forecast", ValueError)

    def test_balance(self):
        with patch("simulation.step", side_effect=ArithmeticError):
            self.fail_job("simulation", ArithmeticError)

    def test_prediction_tampering(self):
        def alter():
            (self.folder / self._testMethodName / "rolling-2024-05-09.npy").write_bytes(
                b"x"
            )

        self.fail_job("verification", ValueError, post=alter)

    def test_metric_failure(self):
        with patch("job.scorecard", side_effect=ValueError):
            self.fail_job("metrics", ValueError)

    def test_future_mutation(self):
        meta, h, model = self.setup
        _, future, _ = read(*self.valid, 42, meta)

        def run(k):
            out = self.folder / k
            out.mkdir()
            return predict(meta, h, future, model, out)[1]

        original = run("old")
        future[3:] = 13
        changed = run("new")
        np.testing.assert_array_equal(original["rolling"][:4], changed["rolling"][:4])
        np.testing.assert_array_equal(original["frozen"][:7], changed["frozen"][:7])
        self.assertFalse(np.array_equal(original["rolling"][4], changed["rolling"][4]))

    def test_bootstrap(self):
        ix, draws = draws_for(self.setup[0])
        x = np.arange(len(ix), dtype=float)
        np.testing.assert_equal(
            bootstrap(ix, draws, x), np.array([sum(x[i] for i in row) for row in draws])
        )
        self.assertEqual(ci(np.full(2000, np.nan)), [None, None, 0])

    def test_zero(self):
        m = metrics(np.zeros(2), np.ones(2))
        self.assertIsNone(m["wape"])
        self.assertEqual(m["zeroMAE"], 1)

    def test_modified_config(self):
        p = self.folder / "config"
        p.write_text("original")
        m = self.folder / "freeze.json"
        save(m, dict(files={"config": sha(p)}))
        p.write_text("modified")
        with self.assertRaisesRegex(RuntimeError, "changed config"):
            launch.verify(self.folder, sha(m))
        with self.assertRaisesRegex(RuntimeError, "manifest drift"):
            launch.verify(self.folder, "x")

    def test_unapproved(self):
        with self.assertRaises(FileNotFoundError):
            launch.approval(self.folder)

    def test_override(self):
        with self.assertRaises(RuntimeError):
            launch.arguments(["launch.py", "--cut=69"])

    def test_duplicate_journal(self):
        launch.receipt(self.folder, "test", None)
        with self.assertRaises(FileExistsError):
            launch.receipt(self.folder, "test", None)

    def test_fefo_and_arrival(self):
        x = lambda v: np.array([float(v)])
        s = State((x(3), x(0)), (x(2), x(0)))
        q = proposal(s, x(4), 2)
        self.assertEqual(q[0], 3)
        s, r = step(s, q, 2, x(4))
        self.assertEqual(
            (r["receipts"][0], r["expired"][0], r["closing"][0]), (2, 0, 1)
        )
        s, r = step(s, x(0), 2, x(0))
        self.assertEqual(
            (r["receipts"][0], r["expired"][0], r["closing"][0]), (3, 1, 3)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
