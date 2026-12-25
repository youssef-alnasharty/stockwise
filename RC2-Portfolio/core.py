import os

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="6")
from pathlib import Path
import hashlib, json, datetime as dt
import duckdb, lightgbm as lgb, numpy as np
from legacy import SCHEMA, BLOCKING, one, features, matrix, fields

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / "build/rc2"
TRAIN = ROOT / "data/raw/train.parquet"
LOCK = json.loads((HERE / "source.lock.json").read_text())
START = dt.date(2024, 3, 28)
SEED = 26062026


def date(d):
    return (START + dt.timedelta(days=int(d))).isoformat()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(p, obj):
    with p.open("x", encoding="utf8") as f:
        json.dump(obj, f, allow_nan=False, indent=2, default=lambda x: x.item())
        f.flush()
        os.fsync(f.fileno())


def verify(p, spec):
    check(p.stat().st_size == spec["bytes"] and sha(p) == spec["sha256"], "checksum")


def read(p, spec, start=0, expected=None):
    verify(p, spec)
    with duckdb.connect(
        config={
            "threads": 4,
            "memory_limit": "3GB",
            "autoload_known_extensions": False,
            "autoinstall_known_extensions": False,
        }
    ) as c:
        c.read_parquet(str(p)).create_view("raw")
        check(dict(r[:2] for r in c.sql("describe raw").fetchall()) == SCHEMA, "schema")
        nulls = c.sql(
            "select count(*) from raw where "
            + " or ".join(k + " is null" for k in SCHEMA)
        ).fetchone()[0]
        check(not nulls, f"null rows {nulls}")
        q = one(c, (HERE / "01_audit.sql").read_text())
        bad = {k: q[k] for k in BLOCKING if q.get(k)}
        check(not bad, f"invalid rows {bad}")
        days = q["days"]
        check(
            days >= 7
            and q["start"] == date(start)
            and q["end"] == date(start + days - 1),
            f"calendar {days} days",
        )
        if expected is None:
            check(
                all(
                    q[k] == v for k, v in LOCK["train_profile"].items() if k != "pairs"
                ),
                "train profile",
            )
        ids = "store_id,product_id,city_id,third_category_id,management_group_id,first_category_id,second_category_id"
        meta = np.column_stack(
            list(
                c.sql(f"select distinct {ids} from raw order by 1,2")
                .fetchnumpy()
                .values()
            )
        )
        n = len(meta)
        q["pairs"] = n
        if expected is None:
            check(n == 50000 and len(np.unique(meta[:, :2], axis=0)) == n, "keys")
            for j, cols in [(0, [0, 2]), (1, [1, 3, 4, 5, 6])]:
                check(
                    len(np.unique(meta[:, cols], axis=0)) == len(np.unique(meta[:, j])),
                    "mapping",
                )
        elif not np.array_equal(meta, expected):
            missing = len(set(map(tuple, expected)) - set(map(tuple, meta)))
            raise ValueError(
                f"key or hierarchy mismatch missing {missing} extra {n-len(expected)+missing}"
            )
        dup = c.sql(
            "select count(*)-count(distinct (store_id,product_id,dt)) from raw"
        ).fetchone()[0]
        check(not dup, f"duplicates {dup}")
        check(q["n"] == n * days, f"missing rows {n*days-q['n']}")
        r = c.sql(
            "select list_sum(hours_sale[7:22])::decimal(16,6)::double y,stock_hour6_22_cnt f from raw order by dt,store_id,product_id"
        ).fetchnumpy()
        a = np.zeros((days, n, 7), "f")
        for i, k in enumerate(("y", "f")):
            a[:, :, i] = r[k].reshape(days, n)
        q["observed_norm"] = str(q["observed_norm"])
    verify(p, spec)
    return meta, a, q


def params():
    return dict(
        num_leaves=63,
        objective="regression_l1",
        max_bin=63,
        learning_rate=0.1,
        bagging_fraction=0.35,
        bagging_freq=1,
        seed=SEED,
        deterministic=True,
        force_col_wise=True,
        num_threads=6,
        verbosity=-1,
    )


def fit(meta, a, path):
    X, names, y = matrix(meta[:, :4], a, len(a), True)
    idx = fields(names, "status")
    cols = [names[i] for i in idx]
    ds = lgb.Dataset(
        X[:, idx], label=y, feature_name=cols, categorical_feature=cols[:4] + ["dow"]
    )
    model = lgb.train(params(), ds, num_boost_round=48)
    check(not path.exists(), "existing model")
    model.save_model(str(path))
    return dict(
        cut=len(a),
        through=date(len(a) - 1),
        rows=len(y),
        features=cols,
        params=params(),
        rounds=model.current_iteration(),
        sha256=sha(path),
        history=hashlib.sha256(a.tobytes()).hexdigest(),
        keys=hashlib.sha256(meta.tobytes()).hexdigest(),
    )


def load_model(meta, a, p, m):
    check(
        m["cut"] == len(a)
        and m["params"] == params()
        and m["history"] == hashlib.sha256(a.tobytes()).hexdigest()
        and m["keys"] == hashlib.sha256(meta.tobytes()).hexdigest()
        and sha(p) == m["sha256"],
        "artifact",
    )
    model = lgb.Booster(model_file=str(p))
    check(
        model.feature_name() == m["features"] and model.current_iteration() == 48,
        "model structure",
    )
    return model
