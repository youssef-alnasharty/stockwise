import unittest
import numpy as np
from stockwise.inventory import State, proposal, step, ratio
from stockwise.p4 import replay
from stockwise.rehearsal import rehearse, final_run


class Inventory(unittest.TestCase):
    def test_arrival_age_and_fefo(self):
        state = State((3.0, 4.0, 0.0), (1.0, 0.0))
        state, r = step(state, 6.0, 2, 2.0)
        self.assertEqual((r["expired"], r["receipts"], r["closing"]), (1, 1, 5))
        state, r = step(state, 0.0, 1, 5.0)
        self.assertEqual((r["receipts"], r["expired"], r["closing"]), (6, 0, 6))
        self.assertEqual(sum(state.pipeline), 0)

    def test_usable_position(self):
        self.assertEqual(proposal(State((9.0, 0.0), (0.0, 1.0)), 4.0, 2), 3)
        self.assertEqual(proposal(State((0.0, 4.0), (3.0, 1.0)), 4.0, 2), 0)

    def test_random_against_explicit_expiry_calendar(self):
        rng = np.random.default_rng(26062026)
        for life in range(1, 5):
            state = State((0.0,) * life, (0.0,) * 5)
            receipts = {}
            lots = {}
            for d in range(500):
                q, need = map(float, rng.integers(0, 16, 2))
                l = int(rng.integers(1, 6))
                receipts[d + l - 1] = receipts.get(d + l - 1, 0) + q
                lots[d + life - 1] = receipts.pop(d, 0)
                state, r = step(state, q, l, need)
                for expiry in sorted(lots):
                    used = min(need, lots[expiry])
                    lots[expiry] -= used
                    need -= used
                self.assertEqual(
                    (r["expired"], r["unmet"], sum(state.pipeline)),
                    (lots.pop(d, 0), need, sum(receipts.values())),
                )
                self.assertEqual(r["closing"], sum(lots.values()))
                self.assertGreaterEqual(min(state.lots), 0)

    def test_invalid_and_empty(self):
        s = State((0.0,), (0.0,))
        self.assertIsNone(ratio(1, 0))
        self.assertEqual(step(s, 2.0, 1, 0.0)[1]["expired"], 2)
        for bad in [-1, np.nan, np.inf]:
            with self.assertRaises(ValueError):
                step(s, bad, 1, 0.0)
        for lead in (0, 2, 1.5):
            with self.assertRaises(ValueError):
                step(s, 0.0, lead, 0.0)

    def test_no_lookahead(self):
        y = np.ones((90, 3))
        changed = y.copy()
        changed[76:] = 100
        for rule in ("MA7", "Fixed", "Lag7", "Buffer", "Quantile"):

            def run(a):
                return replay(
                    a, dict(name="observed", truth=a, history=a), 1, 1, rule, None
                )[1]

            a, b = run(y), run(changed)
            self.assertEqual(a, run(y))
            self.assertEqual(a[:7], b[:7])
            self.assertEqual(a[7]["ordered"], b[7]["ordered"])

    def test_stale(self):
        from stockwise.p4_check import validate

        with self.assertRaises(ValueError):
            validate("2024-06-26")

    def test_fixture(self):
        args = (range(1, 8), ["fixture-A", "fixture-B"])
        h = np.ones((28, 2))
        y = np.zeros((7, 2))
        r, f, p = rehearse(h, y, *args)
        self.assertIsNone(r["wape"])
        self.assertEqual(f["mae"], 1)
        self.assertAlmostEqual(p[-1][0], 1 / 7)
        y[2] = 7
        r, f, q = rehearse(h, y, *args)
        np.testing.assert_equal(p[:3], q[:3])
        self.assertEqual(r["n"], 14)
        with self.assertRaises(ValueError):
            rehearse(h, y, range(7), args[1])
        with self.assertRaises(ValueError):
            rehearse(h, y[:5], *args)
        with self.assertRaises(PermissionError):
            final_run()
