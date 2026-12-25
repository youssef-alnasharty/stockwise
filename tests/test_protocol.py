"""Validate the proposal as a specification. No models run here."""

import json
import unittest
from datetime import date, timedelta

from stockwise.source import LOCK, ROOT

PROTOCOL = json.loads((ROOT / "config/protocol.json").read_text())


class Protocol(unittest.TestCase):
    def test_no_eval_in_folds(self):
        train = LOCK["train_profile"]
        seen = set()
        for fold in PROTOCOL["folds"]:
            a, b, c, d = [
                date.fromisoformat(fold[key])
                for key in (
                    "train_start",
                    "train_end",
                    "validation_start",
                    "validation_end",
                )
            ]
            self.assertEqual(a.isoformat(), train["start"])
            self.assertLess(a, b)
            self.assertEqual(c - b, timedelta(days=1))
            self.assertEqual((d - c).days + 1, 7)
            self.assertLessEqual(d.isoformat(), train["end"])
            days = {c + timedelta(days=i) for i in range(7)}
            self.assertFalse(days & seen)
            seen.update(days)
        self.assertEqual(len(seen), 21)
        self.assertTrue(PROTOCOL["eval_locked"])
        self.assertEqual(PROTOCOL["split"], "train")

    def test_assumption_guards(self):
        p = PROTOCOL["scenarios"]
        self.assertFalse(p["real_orders"])
        for k in (
            "lifetimes_days",
            "lead_times_days",
            "shortage_penalty",
            "disposal_penalty",
        ):
            self.assertGreater(min(p[k]), 0)
        self.assertEqual(PROTOCOL["hours_end_exclusive"] - PROTOCOL["hours_start"], 16)
