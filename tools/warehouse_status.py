"""Inspect the local ledger and pin consumers to a verified current version."""
import argparse
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockwise import warehouse as wh


def inspect(home, required_version=None, required_cutoff=None):
    m = wh.current(home)
    if required_version and required_version != m["data_version"]:
        raise ValueError("Stale downstream artifact. Rebuild against the current data version.")
    if required_cutoff and required_cutoff != max(m["days"]):
        raise ValueError("Unexpected cutoff. Check the latest load and rerun missing days.")
    if m["code_version"] != wh.code_version():
        raise ValueError("Code drift. Use the original code or rebuild in a new warehouse.")
    with wh.connect(home, m["snapshot"]) as c:
        names = {r[0] for r in c.sql("SHOW TABLES").fetchall()}
        if {"incoming","fresh","raw"} & names:
            raise ValueError("Unexpected staging objects in catalog")
        for name, schema in m["schema"].items():
            if dict(r[:2] for r in c.sql(f"DESCRIBE {name}").fetchall()) != schema:
                raise ValueError(f"Schema drift in {name}")
    return dict(snapshot=m["snapshot"], data_version=m["data_version"], cutoff=max(m["days"]),
                quality=m["quality"], invalidations=m["invalidations"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--warehouse", default="warehouse")
    parser.add_argument("--require-version")
    parser.add_argument("--require-cutoff")
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]+", args.warehouse):
        parser.error("Expected warehouse name")
    home = wh.HOME.parent / args.warehouse
    if args.history:
        with closing(sqlite3.connect((home / "ledger.sqlite").as_uri()+"?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            for row in db.execute("SELECT * FROM runs ORDER BY rowid"):
                print(json.dumps(dict(row)))
    try:
        print(json.dumps(inspect(home, args.require_version, args.require_cutoff), indent=2))
    except Exception as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
