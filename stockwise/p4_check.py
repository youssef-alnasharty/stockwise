"""Offline release preflight. No data discovery. Always blocks real scoring."""

import csv
import json
import hashlib
from pathlib import Path
from datetime import date
from math import isclose, isfinite

LOCK = Path("config/replay_hashes.json")
BATCH = Path("build/p4/2024-06-25")


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def validate(as_of="2024-06-25"):
    if as_of != "2024-06-25":
        raise ValueError("stale snapshot")
    files = json.loads(LOCK.read_text())
    if any(sha(Path(p)) != h for p, h in files["source"].items()):
        raise ValueError("release changed")
    prior = files["prior"]
    for name in ["panel.npz", "69_status.npy", "76_status.npy", "83_status.npy"]:
        key = "build/p3/run/" + name
        if sha(Path(key)) != prior[key]:
            raise ValueError("unqualified P3 artifact")
    for name, h in json.loads((BATCH / "manifest.json").read_text()).items():
        if sha(BATCH / name) != h:
            raise ValueError("changed output")
    with (BATCH / "alerts.csv").open() as f:
        rows = list(csv.DictReader(f))
    if len(set(r["key"] for r in rows)) != len(rows):
        raise ValueError("duplicate")
    with (BATCH / "comparison.csv").open() as f:
        runs = list(csv.DictReader(f))
    with (BATCH / "daily.csv").open() as f:
        daily = list(csv.DictReader(f))
    if len(runs) != 296 or len(daily) != 21 * len(runs):
        raise ValueError("incomplete comparison")
    for r in runs:
        a, b, o, h, u = map(
            float,
            [
                r["shortage"],
                r["waste"],
                0.2 if r["path"] == "ordering" else 0,
                0.5 if r["path"] == "holding" else 0.1,
                int(r["path"] == "terminal"),
            ],
        )
        cost = sum(
            float(r[k]) * v
            for k, v in zip(
                ("unmet", "expired", "ordered", "closing", "pending", "end"),
                (a, b, o, h, u, u),
            )
        )
        if not isfinite(cost) or not isclose(cost, float(r["cost"]), abs_tol=1e-8):
            raise ValueError("repricing failed")
    return dict(
        as_of=as_of,
        watch=len(rows),
        drift=sum(r["drift"] == "True" for r in rows),
        outstanding=sum(r["outcome"] == "pending" for r in rows),
        overdue=date.today() > date(2024, 6, 26),
        holdout="BLOCKED",
        runs=len(runs),
        daily=len(daily),
    )


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
