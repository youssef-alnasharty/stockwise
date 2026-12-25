"""Shared direct horizons. All indices exclusive of the target."""

from .p3 import *
import lightgbm as lgb
import gc


def controls(y, end, h):
    s = y[:end]
    weekday = s[h - 8 :: -7][:4]
    ses = s[0]
    for v in s[1:]:
        ses = 0.3 * v + 0.7 * ses
    return np.stack([s[-1], weekday[0], s[-7:].mean(0), np.median(weekday, 0), ses])


base = ["naive", "lag7", "mean7", "median4", "ses"]
experiments = [
    "status",
    "raw",
    "recovered",
    "promotion",
    "weather",
    "no_ids",
    "no_calendar",
    "no_roll",
    "no_lags",
    "q10",
    "q50",
    "q90",
]


def matrix(k, a, c, train):
    dates = []
    for d in range(28, c) if train else range(c, c + 7):
        h = 2 + d % 6
        dates.extend(
            [(d, 1), (d - h + 1, h)]
            if train and d - h + 1 >= 28
            else [(d, 1)] if train else [(d, 1), (c, d - c + 1)]
        )
    for i, (end, h) in enumerate(dates):
        x = features(k, a, end, h)
        if i == 0:
            X = np.empty((len(dates), len(k), len(x)), "f")
        X[i] = np.column_stack(list(x.values()))
    labels = np.concatenate([a[e + h - 1, :, 0] for e, h in dates]) if train else None
    return X.reshape(-1, len(x)), list(x), labels


def fields(names, mode):
    def ok(n):
        if n.startswith("extra"):
            return mode == "recovered"
        if n in ("promo", "active"):
            return mode == "promotion"
        if n in ("temp", "rain"):
            return mode == "weather"
        if mode == "raw" and n.startswith(("flag", "full")):
            return False
        if mode == "no_ids" and n in names[:4]:
            return False
        if mode == "no_calendar" and n == "dow":
            return False
        if mode == "no_roll" and n.startswith(("mean", "sd")):
            return False
        if mode == "no_lags" and n.startswith(("lag", "match")):
            return False
        return True

    return [i for i, n in enumerate(names) if ok(n)]


def fit(data, val, mode, leaves, id):
    t = clock()
    X, names, y = data
    idx = fields(names, mode)
    cols = [names[i] for i in idx]
    ds = lgb.Dataset(
        X[:, idx],
        label=y,
        feature_name=cols,
        categorical_feature=[v for v in cols if v in names[:4] + ["dow"]],
    )
    params = dict(
        num_leaves=leaves,
        objective="regression_l1",
        max_bin=63,
        learning_rate=0.1,
        bagging_fraction=0.35,
        bagging_freq=1,
        seed=seed,
        deterministic=True,
        force_col_wise=True,
        num_threads=6,
        verbosity=-1,
    )
    if mode.startswith("q"):
        params.update(objective="quantile", alpha=int(mode[1:]) / 100)
    model = lgb.train(params, ds, num_boost_round=48)
    elapsed = clock() - t
    path = out / (id + ".txt")
    model.save_model(str(path))
    start = clock()
    p = model.predict(val[:, idx], num_threads=6).clip(0)
    infer = clock() - start
    record(
        id,
        t,
        params=params,
        features=cols,
        rows=len(y),
        fit=elapsed,
        infer=infer,
        n=len(p),
        bytes=path.stat().st_size,
        sha=sha(path),
    )
    return p.reshape(7, 2, -1)


def load():
    z = np.load(out / "panel.npz")
    return z["keys"], np.dstack([z["data"], np.load(out / "extra.npy")])


def run(c, k, a):
    t = clock()
    y = a[:, :, 0]
    b = []
    for i in range(7):
        b.append([controls(y, c + i, 1), controls(y, c, i + 1)])
    np.save(out / f"{c}_controls", np.array(b))
    record(f"{c}_controls", t)
    sample = hashes(k) % 10 == 0
    inner = matrix(k[sample], a[:, sample], c - 7, True)
    v = matrix(k[sample], a[:, sample], c - 7, False)[0]
    truth = y[c - 7 : c, sample]
    scores = {}
    for n in (31, 63):
        p = fit(inner, v, "status", n, f"{c}_inner{n}")
        scores[n] = abs(p[:, 0] - truth).sum() / truth.sum(dtype="d")
    leaves = min(scores, key=scores.get)
    q = np.sort(
        [fit(inner, v, m, leaves, f"{c}_inner{m}") for m in experiments[-3:]], axis=0
    )
    pad = np.quantile(
        np.maximum(q[0] - truth[:, None], truth[:, None] - q[2]), 0.8, axis=(0, 2)
    ).clip(0)
    (out / f"{c}_tuning.json").write_text(
        json.dumps(
            dict(
                scores=scores, pad=pad.tolist(), pairs=int(sample.sum()), leaves=leaves
            )
        )
    )
    data = matrix(k, a, c, True)
    val = matrix(k, a, c, False)[0]
    for mode in experiments:
        id = f"{c}_{mode}"
        p = fit(data, val, mode, leaves, id)
        np.save(out / id, p)
        gc.collect()


if __name__ == "__main__":
    (out / "code.json").write_text(
        json.dumps({p.name: sha(p) for p in Path(__file__).parent.glob("p3*.py")})
    )
    k, a = load()
    for c in cuts:
        run(c, k, a)
