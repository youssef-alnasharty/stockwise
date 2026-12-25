"""Versioned training warehouse. Only the catalog transaction publishes a snapshot."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
import uuid
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import duckdb

from .pipeline import BUILD, dump
from .quality import SCHEMA, audit, one, sql_file
from .source import LOCK, RAW, ROOT, TRAIN, sha

HOME = BUILD / "p2" / "warehouse"
PROFILE = LOCK["train_profile"]
KEY = "store_id,product_id"
TABLES = ("dim_store", "dim_product", "dim_date", "mart_city_day", "mart_city_hour",
          "mart_coverage", "mart_review", "mart_sensitivity")
SQL = ("01_audit.sql", "02_daily.sql", "06_weekly.sql", "07_sensitivity.sql", "08_warehouse.sql")


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def code_version():
    files = [Path(__file__), ROOT / "stockwise/quality.py", ROOT / "stockwise/source.py",
             ROOT / "stockwise/pipeline.py", *(ROOT / "sql" / name for name in SQL)]
    return digest([duckdb.__version__, LOCK["revision"], PROFILE, *[sha(f) for f in files]])


@contextmanager
def writer(home):
    home.mkdir(parents=True, exist_ok=True)
    with (home / "writer.lock").open("a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Warehouse writer busy") from exc
        yield  # OS releases the lock even on process death.


def ledger(home):
    db = sqlite3.connect(home / "ledger.sqlite")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(
          run_id TEXT PRIMARY KEY, previous_success TEXT, started_utc TEXT, finished_utc TEXT,
          status TEXT, split TEXT, parameters TEXT, code_version TEXT, source_checksum TEXT,
          data_version TEXT, quality TEXT, error TEXT, snapshot TEXT, manifest_sha TEXT);
        CREATE TABLE IF NOT EXISTS current(id INTEGER PRIMARY KEY CHECK(id=1), run_id TEXT REFERENCES runs);
    """)
    return db


def lookup(db, run=None):
    row = db.execute("""SELECT snapshot,manifest_sha FROM runs
        WHERE run_id=coalesce(?,(SELECT run_id FROM current)) AND status='success'""", (run,)).fetchone()
    if not row:
        raise ValueError("No successful release for this run")
    return row


def read_manifest(home, row, check=True):
    path = home / row[0] / "manifest.json"
    if sha(path) != row[1]:
        raise ValueError("Manifest integrity failure")
    m = json.loads(path.read_text())
    if check:
        if sha(path.parent / "warehouse.duckdb") != m["database_sha256"]:
            raise ValueError("Database integrity failure")
        for day, part in m["days"].items():
            if sha(home / part["path"]) != part["sha256"]:
                raise ValueError(f"Partition integrity failure {day}")
    return m


def current(home=HOME, run=None):
    with closing(sqlite3.connect((home / "ledger.sqlite").as_uri()+"?mode=ro", uri=True)) as db:
        return read_manifest(home, lookup(db, run))


def connect(home=HOME, run=None):
    m = current(home, run)
    return duckdb.connect(str(home / m["snapshot"] / "warehouse.duckdb"), read_only=True,
                          config={"threads": 4, "memory_limit": "2300MB"})


def literal(path):
    return "'" + str(path).replace("'", "''") + "'"


def sorted_hash(c, query, tmp):
    path = tmp / "ordered.csv"
    c.sql(query).write_csv(str(path), header=True)
    result = sha(path)
    path.unlink()
    return result


def dates(start, end):
    return [(start + timedelta(days=i)).isoformat() for i in range((end-start).days+1)]


def source(correction):
    if correction is None:
        return RAW, TRAIN["sha256"], TRAIN["bytes"]
    # Reviewed local train-only, complete replacement day. No arbitrary input paths.
    spec = json.loads((ROOT / "config/train_corrections.json").read_text())[correction]
    if not re.fullmatch("[0-9a-f]{64}", spec["sha256"]) or spec["split"] != "train":
        raise ValueError("Invalid correction registration")
    return ROOT / "data/corrections" / spec["sha256"] / "train.parquet", spec["sha256"], spec["bytes"]


def stage(c, path, selected, folder, correction):
    c.execute(f"CREATE TEMP VIEW incoming AS FROM read_parquet({literal(path)}, hive_partitioning=false)")
    if dict(r[:2] for r in c.sql("DESCRIBE incoming").fetchall()) != SCHEMA:
        raise ValueError("Schema drift in train")
    if correction and c.sql("SELECT DISTINCT dt FROM incoming").fetchall() != [(selected[0],)]:
        raise ValueError("Correction must contain exactly the registered day")
    c.execute(f"""COPY (SELECT *, dt AS shard FROM incoming
                 WHERE dt BETWEEN '{selected[0]}' AND '{selected[-1]}')
                 TO {literal(folder)} (FORMAT PARQUET, ROW_GROUP_SIZE 8192, PARTITION_BY(shard), FILENAME_PATTERN 'part_{{i}}')""")


def partition(c, home, target, tmp, day, checksum, previous, correction):
    paths = sorted((tmp / f"shard={day}").glob("part_*.parquet"))
    if not paths:
        raise ValueError(f"Missing date {day}")
    files = ",".join(map(literal, paths))
    c.execute(f"CREATE OR REPLACE TEMP TABLE raw AS FROM read_parquet([{files}], hive_partitioning=false)")
    expected = dict(PROFILE, n=PROFILE["pairs"], start=day, end=day, days=1)
    checks = audit(c, expected)
    c.execute("DROP TABLE IF EXISTS daily")
    c.execute(sql_file("02_daily.sql"))
    out = target / f"{day}.parquet"
    c.sql(f"""SELECT d.*,r.sale_amount,r.hours_sale,r.hours_stock_status,r.discount,
              r.precpt,r.avg_humidity,r.avg_wind_level
              FROM daily d JOIN raw r USING({KEY}) ORDER BY {KEY}""").write_parquet(
                  str(out), compression="zstd")
    file_sha = sha(out)
    if previous and previous["sha256"] == file_sha and previous["source"] == checksum:
        out.unlink()
        return previous
    c.execute(f"CREATE OR REPLACE TEMP VIEW fresh AS FROM read_parquet({literal(out)})")
    if c.sql("SELECT count(*),sum(flagged),sum(sales_norm) FROM fresh").fetchone() != (
            checks["n"], checks["flagged"], Decimal(checks["observed_norm"])):
        raise ValueError("Daily write reconciliation")
    return {"path": out.relative_to(home).as_posix(), "sha256": file_sha, "source": checksum,
            "loaded_at": now(), "correction": correction, "checks": checks,
            "keys": sorted_hash(c, f"SELECT {KEY} FROM fresh ORDER BY {KEY}", tmp),
            "rows": sorted_hash(c, f"SELECT * FROM fresh ORDER BY {KEY}", tmp)}


def weekly(c, cutoff):
    c.execute("""CREATE OR REPLACE TEMP VIEW review_window AS
        SELECT city_id,store_id,product_id,day_key,DATE '{0}'-day_key AS age,
               flagged,window_sales_norm AS qty
        FROM parts WHERE day_key BETWEEN DATE '{0}'-34 AND DATE '{0}'""".format(cutoff))
    c.execute("CREATE OR REPLACE TEMP TABLE weekly AS " + sql_file("06_weekly.sql"),
              {"revision": LOCK["revision"]})
    c.execute("CREATE OR REPLACE TEMP TABLE sensitivity AS " + sql_file("07_sensitivity.sql"))


def build_catalog(c, home, parts, selected, old, tmp):
    if len({p["keys"] for p in parts.values()}) != 1:
        raise ValueError("Pair membership drift")
    c.execute("CREATE TABLE partition_lineage(day_key DATE PRIMARY KEY,loaded_at TIMESTAMPTZ,source_sha VARCHAR)")
    c.executemany("INSERT INTO partition_lineage VALUES (?,?,?)",
                  [(d, p["loaded_at"], p["source"]) for d, p in parts.items()])
    files = ",".join(literal(home / p["path"]) for p in parts.values())
    c.execute(f"CREATE VIEW parts AS SELECT * FROM read_parquet([{files}], hive_partitioning=false)")
    c.execute(sql_file("08_warehouse.sql"))
    if old:
        prior = home / old["snapshot"] / "warehouse.duckdb"
        c.execute(f"ATTACH {literal(prior)} AS prior_db (READ_ONLY)")
    # Re-expand only changed or explicitly replayed dates.
    scope = f"day_key BETWEEN DATE '{selected[0]}' AND DATE '{selected[-1]}'"
    c.execute(f"""CREATE TABLE mart_city_hour AS
        SELECT city_id,day_key,hour_start,count(*) AS n,sum(status) AS flagged,
               countif(status=1 AND sold>0) AS mixed_slots,sum(sold) AS sales_norm
        FROM fct_pair_hour WHERE {scope} GROUP BY ALL""")
    if old:
        c.execute(f"INSERT INTO mart_city_hour SELECT * FROM prior_db.mart_city_hour WHERE NOT ({scope})")
    weekly(c, max(parts))
    limit = " LIMIT 0" if len(parts) < 35 else ""
    c.execute("CREATE TABLE mart_review AS SELECT * FROM weekly" + limit)
    c.execute("CREATE TABLE mart_sensitivity AS SELECT * FROM sensitivity" + limit)
    return validate(c, parts, tmp)


def validate(c, parts, tmp):
    invalid = c.sql("""
      WITH h AS (SELECT city_id,day_key,count(DISTINCT hour_start) AS hrs,
                  sum(n) AS slots,sum(flagged) AS flags,sum(sales_norm) AS sold
                  FROM mart_city_hour GROUP BY ALL)
      SELECT count(*) FROM h FULL JOIN mart_city_day USING(city_id,day_key)
      WHERE hrs IS DISTINCT FROM 16 OR slots IS DISTINCT FROM n*16
      OR flags IS DISTINCT FROM flagged OR sold IS DISTINCT FROM window_sales_norm
    """).fetchone()[0]
    if invalid:
        raise ValueError(f"{invalid} unreconciled city-days")
    if c.sql("""SELECT count(*) FROM parts p
            LEFT JOIN dim_store s USING(store_id,city_id)
            LEFT JOIN dim_product k USING(product_id)
            LEFT JOIN dim_date d USING(day_key)
            WHERE s.store_id IS NULL OR k.product_id IS NULL OR d.day_key IS NULL""").fetchone()[0]:
        raise ValueError("Orphan fact")
    totals = one(c, """SELECT sum(n) AS pair_days,sum(n)*16 AS slots,sum(flagged) AS flagged,
             sum(affected) AS affected,sum(full_window) AS full_window,
             sum(sales_norm)::VARCHAR AS sales_24h,sum(window_sales_norm)::VARCHAR AS sales_16h,
             (SELECT sum(mixed_slots) FROM mart_city_hour) AS mixed,
             (SELECT sum(price_reviews) FROM mart_coverage) AS price_reviews,
             (SELECT countif(any_alert) FROM mart_review) AS alerts FROM mart_city_day""")
    if totals["pair_days"] != len(parts)*PROFILE["pairs"]:
        raise ValueError("Missing pair days")
    expected = [PROFILE["stores"], PROFILE["products"], len(parts), PROFILE["cities"]*len(parts),
                PROFILE["cities"]*len(parts)*16, len(parts),
                PROFILE["pairs"] if len(parts)>=35 else 0, (PROFILE["cities"]+1)*9 if len(parts)>=35 else 0]
    hashes = {}
    for table, count in zip(TABLES, expected, strict=True):
        if c.sql(f"SELECT count(*) FROM {table}").fetchone()[0] != count:
            raise ValueError(f"Invalid grain in {table}")
        hashes[table] = sorted_hash(c, f"SELECT * FROM {table} ORDER BY ALL", tmp)
    hashes["parts"] = digest([(d, p["rows"]) for d,p in parts.items()])
    hashes["keys"] = digest([(d, p["keys"]) for d,p in parts.items()])
    schema = {t: dict((r[0], r[1]) for r in c.sql(f"DESCRIBE {t}").fetchall())
              for t in (*TABLES, "fct_pair_day", "fct_pair_hour", "feature_history", "bi_daily")}
    if c.sql("SELECT count(*) FROM (SELECT store_id,product_id FROM mart_review GROUP BY ALL HAVING count(*)<>1)").fetchone()[0]:
        raise ValueError("Duplicate review keys")
    return totals, hashes, schema


def materialize(home, target, params, old, checksum, path, version):
    start, end, cutoff = (date.fromisoformat(params[k]) for k in ("from", "to", "as_of"))
    first = date.fromisoformat(PROFILE["start"])
    if not first <= start <= end <= cutoff <= date.fromisoformat(PROFILE["end"]):
        raise ValueError("Expected train start <= from <= to <= as-of <= train end")
    correction = params["correction"]
    if correction and (start != end or correction != str(start) or not old):
        raise ValueError("Correction requires one existing day")
    prior = old["days"] if old else {}
    selected = dates(start, end)
    if correction and correction not in prior:
        raise ValueError("No existing partition to correct")
    if sorted(set(prior).union(selected)) != dates(first, cutoff):
        raise ValueError("Incomplete history or regressing cutoff")
    if old and old["code_version"] != version:
        raise ValueError("Code changed. Rebuild in a new warehouse.")
    if not correction and any(prior.get(d, {}).get("correction") for d in selected):
        raise ValueError("Refusing to overwrite a registered correction with base data")
    parts = prior.copy()
    database = target / "warehouse.duckdb"
    with tempfile.TemporaryDirectory(dir=target) as scratch, duckdb.connect(
            str(database), config={"threads":4, "memory_limit":"2300MB"}) as c:
        tmp = Path(scratch)
        c.execute('SET partitioned_write_flush_threshold=8192')
        # Limit concurrent per-partition list buffers during fan-out.
        c.execute("SET threads=2")
        stage(c, path, selected, tmp, correction)
        c.execute("SET threads=4")
        for day in selected:
            parts[day] = partition(c, home, target, tmp, day, checksum, prior.get(day), correction)
        if sha(path) != checksum:
            raise ValueError("Source changed during processing")
        totals, hashes, schema = build_catalog(c, home, parts, selected, old, tmp)
    changed = [d for d in selected if d in prior and parts[d]["rows"] != prior[d]["rows"]]
    invalidated = [{"event_day": d, "review_through": str(date.fromisoformat(d)+timedelta(days=34)),
                    "features_and_artifacts_from": d, "superseded_version": old["data_version"]}
                   for d in changed]
    m = dict(snapshot=target.name, code_version=version, days=parts, quality=totals, hashes=hashes,
             data_version=digest([version, hashes, [p["source"] for p in parts.values()]]),
             database_sha256=sha(database), schema=schema, invalidations=invalidated,
             base_revision=LOCK["revision"], split="train", duckdb=duckdb.__version__,
             availability="Simulated local close at next midnight")
    dump(target / "manifest.json", m)
    return m


def publish(db, run, m, manifest_sha):
    with db:
        db.execute("""UPDATE runs SET status='success', finished_utc=?, data_version=?, quality=?,
                      snapshot=?, manifest_sha=? WHERE run_id=?""",
                   (now(), m["data_version"], json.dumps(m["quality"]), m["snapshot"], manifest_sha, run))
        db.execute("INSERT OR REPLACE INTO current VALUES(1,?)", (run,))


def execute(home=HOME, *, start=None, end=None, as_of=None, correction=None, rollback=None):
    home = home.resolve()
    params = {"as_of":as_of, "from":start, "to":end, "correction":correction, "rollback":rollback}
    run, version = uuid.uuid4().hex, code_version()
    with writer(home), closing(ledger(home)) as db:
        with db:
            db.execute("""UPDATE runs SET status='interrupted', finished_utc=?,
                error='Writer exited before publication' WHERE status='running'""", (now(),))
            db.execute("""INSERT INTO runs(run_id,previous_success,started_utc,status,split,parameters,code_version)
                VALUES(?,(SELECT run_id FROM current),?,'running','train',?,?)""",
                       (run, now(), json.dumps(params), version))
        try:
            if rollback:
                row = lookup(db, rollback)
                m = read_manifest(home, row)
                manifest_sha = row[1]
                with db:
                    db.execute("UPDATE runs SET source_checksum=? WHERE run_id=?",
                               (digest({d:p["source"] for d,p in m["days"].items()}), run))
            else:
                path, expected, size = source(correction)
                checksum = sha(path)
                with db:
                    db.execute("UPDATE runs SET source_checksum=? WHERE run_id=?", (checksum,run))
                if checksum != expected or path.stat().st_size != size:
                    raise ValueError("Train checksum or size mismatch")
                old = read_manifest(home, lookup(db)) if db.execute("SELECT * FROM current").fetchone() else None
                target = home / run
                target.mkdir()
                m = materialize(home, target, params, old, checksum, path, version)
                manifest_sha = sha(target / "manifest.json")
            if code_version() != version:
                raise ValueError("Transformation code changed during the run")
            publish(db, run, m, manifest_sha)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            with db:
                db.execute("UPDATE runs SET status='failed',finished_utc=?,error=? WHERE run_id=?",
                           (now(), error, run))
            quarantine = home / "quarantine"
            quarantine.mkdir(exist_ok=True)
            dump(quarantine / f"{run}.json", dict(run_id=run, parameters=params, error=error,
                                                   observed_sha=locals().get("checksum")))
            raise
    return dict(run_id=run, **{k:m[k] for k in ("snapshot","data_version","quality","hashes")})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--warehouse", default="warehouse")
    cli.add_argument("--from", dest="start")
    cli.add_argument("--to", dest="end")
    cli.add_argument("--as-of")
    cli.add_argument("--correction", help="registered replacement train date")
    cli.add_argument("--rollback", help="previous successful run ID")
    args = vars(cli.parse_args())
    name = args.pop("warehouse")
    if not re.fullmatch("[a-zA-Z0-9_-]+", name):
        cli.error("Expected a local warehouse name")
    if args["rollback"]:
        if any(v for k,v in args.items() if k!="rollback"):
            cli.error("Rollback cannot be combined with a load")
    elif not all(args[k] for k in ("as_of","start","end")):
        cli.error("Supply --from, --to and --as-of")
    try:
        print(json.dumps(execute(HOME.parent / name, **args)))
    except Exception as exc:
        sys.exit(f"Warehouse failed: {exc}")


if __name__ == "__main__":
    main()
