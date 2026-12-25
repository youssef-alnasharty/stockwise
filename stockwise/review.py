"""Train-only weekly review. The frozen v1 pipeline remains independent."""

import tempfile
from datetime import date, timedelta
from pathlib import Path

import duckdb

from .pipeline import BUILD, connect, dump
from .quality import sql_file
from .source import LOCK, RAW, TRAIN, sha, verify

VERSION = "v2.1"
ORDER = "delta_h DESC, current_h DESC, store_id, product_id"


def calculate(con, cutoff: date, expected_pairs: int):
    con.execute("""
        CREATE OR REPLACE TEMP TABLE review_window AS
        SELECT city_id, store_id, product_id, dt::DATE AS day_key,
               $cutoff - dt::DATE AS age, stock_hour6_22_cnt AS flagged,
               list_sum(hours_sale[7:22])::DECIMAL(16,6) AS qty
        FROM raw WHERE dt::DATE BETWEEN $cutoff - 34 AND $cutoff
    """, {"cutoff": cutoff})
    counts = con.sql("""
        WITH series AS (
            SELECT store_id, product_id, count(*) AS n, count(DISTINCT day_key) AS dates,
                count(DISTINCT city_id) AS cities,
                countif(city_id IS NULL OR store_id IS NULL OR product_id IS NULL
                    OR flagged IS NULL OR flagged NOT BETWEEN 0 AND 16
                    OR qty IS NULL OR qty < 0) AS invalid
            FROM review_window GROUP BY store_id, product_id
        )
        SELECT count(*), countif(n <> 35 OR dates <> 35 OR cities <> 1 OR invalid > 0)
        FROM series
    """).fetchone()
    if counts != (expected_pairs, 0) or not expected_pairs:
        raise ValueError("Expected 35 distinct consecutive valid dates per store and SKU")
    con.execute("CREATE OR REPLACE TEMP TABLE weekly AS " + sql_file("06_weekly.sql"),
                {"revision": LOCK["revision"]})
    con.execute("CREATE OR REPLACE TEMP TABLE sensitivity AS " + sql_file("07_sensitivity.sql"))


def release(cutoff: date):
    profile = LOCK["train_profile"]
    if not date.fromisoformat(profile["start"]) + timedelta(days=34) <= cutoff <= date.fromisoformat(profile["end"]):
        raise ValueError("Cutoff must be in train with 35 days of history")
    verify(RAW)
    target = BUILD / VERSION / cutoff.isoformat()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder, connect() as con:
        stage = Path(folder)
        calculate(con, cutoff, profile["pairs"])
        for name, query in {
            "weekly": f"SELECT * FROM weekly ORDER BY {ORDER}",
            "shortlist": f"SELECT * FROM weekly WHERE shortlisted ORDER BY {ORDER}",
            "sensitivity": "SELECT * FROM sensitivity ORDER BY scope_id, min_days, extra_h",
        }.items():
            con.sql(query).write_csv(str(stage / f"{name}.csv"), header=True)
        manifest = {
            "version": VERSION, "as_of": cutoff.isoformat(), "split": "train",
            "dataset": LOCK["dataset"], "revision": LOCK["revision"],
            "input_sha256": TRAIN["sha256"], "duckdb": duckdb.__version__,
            "files": {p.name: sha(p) for p in stage.iterdir()},
        }
        dump(stage / "manifest.json", manifest)
        if target.exists():
            for name in [*manifest["files"], "manifest.json"]:
                if sha(target / name) != sha(stage / name):
                    raise ValueError(f"Existing release differs in {name}. Preserve it and version changes.")
        else:
            stage.rename(target)
    print(f"Verified {VERSION} review through {cutoff} in {target}")
