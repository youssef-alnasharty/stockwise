from core import *
from inventory import ratio, positive
import csv

NAMES = ("MA7", "Lag7", "Median4", "Status")


def write(p, rows):
    with p.open("x", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def issue(meta, hist, h, model):
    x = features(meta[:, :4], hist, len(hist), h)
    X = np.column_stack([x[k] for k in model.feature_name()]).astype("f")
    s = hist[:, :, 0]
    matches = s[h - 8 :: -7][:4]
    raw = model.predict(X, num_threads=6)
    check(np.isfinite(raw).all(), "nonfinite Status")
    pred = np.stack(
        [
            s[-7:].mean(0),
            matches[0],
            np.median(matches, 0),
            raw.clip(0),
        ]
    )
    return positive(pred)


def predict(meta, hist, future, model, out):
    n = len(meta)
    cut = len(hist)
    days = len(future)
    a = np.empty((cut + days, n, 7), "f")
    a[:cut] = hist
    rolling = []
    frozen = []
    ledger = {}
    for i in range(days):
        past = a[: cut + i]
        for mode, count, dest in [("rolling", 1, rolling), ("frozen", 7, frozen)]:
            if i % count or days - i < count:
                continue
            batch = np.array([issue(meta, past, h, model) for h in range(1, count + 1)])
            check(batch.shape == (count, 4, n), "missing predictions")
            positive(batch)
            p = out / f"{mode}-{date(cut+i)}.npy"
            with p.open("xb") as f:
                np.save(f, batch)
                f.flush()
                os.fsync(f.fileno())
            ledger[p.name] = sha(p)
            dest.extend(batch)
        a[cut + i] = future[i]
    save(out / "issues.json", ledger)
    return a, dict(rolling=np.array(rolling), frozen=np.array(frozen)), ledger


def draws_for(meta):
    stores, ix = np.unique(meta[:, 0], return_inverse=True)
    return ix, np.random.default_rng(SEED).integers(
        len(stores), size=(2000, len(stores))
    )


def bootstrap(ix, draws, x):
    return np.bincount(ix, weights=x)[draws].sum(1)


def ci(x):
    v = x[np.isfinite(x)]
    return [*np.quantile(v, [0.025, 0.975]), len(v)] if len(v) else [None, None, 0]


def divide(x, y):
    return np.divide(x, y, out=np.full_like(x, np.nan, dtype=float), where=y != 0)


def metrics(y, p):
    e = p - y
    z = y == 0
    v = y.sum()
    return dict(
        rows=y.size,
        volume=v,
        coverage=ratio(e.size, y.size),
        wape=ratio(abs(e).sum(), v),
        bias=ratio(e.sum(), v),
        mae=ratio(abs(e).sum(), e.size),
        zeros=z.sum(),
        zeroMAE=ratio(abs(e[z]).sum(), z.sum()),
    )


def scorecard(meta, a, cut, preds, out):
    rows = []
    intervals = {}
    summary = {}
    ix, draws = draws_for(meta)
    for mode, p in preds.items():
        d = len(p)
        weeks = d // 7
        y = a[cut : cut + d, :, 0].astype(float)
        check(
            p.shape == (d, 4, len(meta))
            and d == ((len(a) - cut) if mode == "rolling" else (len(a) - cut) // 7 * 7),
            "coverage",
        )
        positive(p)
        groups = {"all": np.ones_like(y, bool)}
        for name, vals in [
            ("city", meta[:, 2]),
            ("volume", a[:cut, :, 0].mean(0)),
            ("exposure", (a[:cut, :, 1] > 0).mean(0)),
        ]:
            if name != "city":
                vals = np.searchsorted(np.quantile(vals, [0.25, 0.5, 0.75]), vals) + 1
            for v in np.unique(vals):
                groups[f"{name}-{v}"] = np.broadcast_to(vals == v, y.shape)
        t = np.arange(d)[:, None]
        for i in range(d):
            groups[date(cut + i)] = t == i
        for i in range((d + 6) // 7):
            groups[f"week-{i+1}"] = t // 7 == i
            if weeks >= 2 and i < weeks:
                groups[f"omit-{i+1}"] = t // 7 != i
        for city in np.unique(meta[:, 2]):
            for i in range((d + 6) // 7):
                groups[f"city-{city}-week-{i+1}"] = (t // 7 == i) & (meta[:, 2] == city)
        if mode == "frozen":
            for i in range(7):
                groups[f"horizon-{i+1}"] = t % 7 == i
        for cohort, ok in [
            ("observed", groups["all"]),
            ("clear", a[cut : cut + d, :, 1] == 0),
        ]:
            key = mode + "-" + cohort
            summary[key] = {}
            intervals[key] = {}
            for g, mask in groups.items():
                m = mask & ok
                actual = y[m]
                for j, name in enumerate(NAMES):
                    r = metrics(actual, p[:, j][m])

                    if j == 0:
                        ref = metrics(actual, p[:, 1][m])
                    for k in ["wape", "bias", "mae"]:
                        diff = None if r[k] is None else r[k] - ref[k]
                        r[k + "Delta"] = diff
                        r[k + "Relative"] = (
                            ratio(diff, ref[k]) if diff is not None else None
                        )
                    rows.append(dict(track=key, group=g, method=name, **r))
                    if g == "all":
                        summary[key][name] = r

            def sample(x):
                return bootstrap(ix, draws, (x * ok).sum(0))

            vol = sample(y)
            counts = sample(np.ones_like(y))
            for j in [1, 0, 2, 3]:
                e = p[:, j] - y
                ae = sample(abs(e))
                b = dict(
                    wape=divide(ae, vol),
                    bias=divide(sample(e), vol),
                    mae=divide(ae, counts),
                )
                if j == 1:
                    base = b
                intervals[key][NAMES[j]] = {
                    k: dict(
                        level=ci(v),
                        deltaLag7=ci(v - base[k]),
                        relativeLag7=ci(divide(v - base[k], base[k])),
                    )
                    for k, v in b.items()
                }
    write(out / "scores.csv", rows)
    save(out / "bootstrap.json", intervals)
    r = summary["rolling-observed"]["MA7"]
    passed = (
        r["coverage"] == 1
        and r["wape"] is not None
        and r["wape"] <= min(0.40, summary["rolling-observed"]["Lag7"]["wape"])
        and abs(r["bias"]) <= 0.05
    )
    return dict(
        scores=summary, forecastCriteriaMet=passed, frozenTail=(len(a) - cut) % 7
    )
