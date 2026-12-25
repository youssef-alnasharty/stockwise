"""Compact offline replay cube. Reject modified batch files."""

from .p4 import OUT, CONFIG, digest
from pathlib import Path
import csv
import json
import math

root = OUT / CONFIG["cutoff"]
for name, h in json.loads((root / "manifest.json").read_text()).items():
    if digest(root / name) != h:
        raise ValueError(name)


def read(name):
    with (root / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


rows = read("comparison")
daily = read("daily")
cube = []
groups = {}
for day in daily:
    groups.setdefault(tuple(list(day.values())[:6]), []).append(day)
for i, row in enumerate(rows):
    days = groups[tuple(list(row.values())[:6])]
    if len(days) != 21 or any(any(d[k] != row[k] for k in list(row)[:6]) for d in days):
        raise ValueError("unaligned")
    if not math.isclose(sum(float(d["cost"]) for d in days), float(row["cost"])):
        raise ValueError("cost")
    cube.append(
        dict(
            key="|".join(list(row.values())[:5]),
            policy=row["policy"],
            **{
                k: round(float(row[k]), 6)
                for k in ("fill", "wasteRate", "cost", "service", "end", "pending")
            },
            days=[
                [
                    round(float(d[k]), 3)
                    for k in (
                        "closing",
                        "expired",
                        "unmet",
                        "cost",
                        "ordered",
                        "receipts",
                    )
                ]
                for d in days
            ]
        )
    )
(root / "replay.json").write_text(
    json.dumps(cube, separators=(",", ":"))
)
