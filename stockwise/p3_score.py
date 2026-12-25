"""Score joined predictions only after forecasting. All counts are pair-days."""

from .p3_fit import *
import csv

report = out / "results"
report.mkdir(exist_ok=True)


def write(name, rows):
    with (report / (name + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def ratio(x, y):
    return x / y if y else None


def masking(k):
    m = np.load(out / "masks.npy")
    i, d, n, s, b, y, p, r, unsupported = m.T
    assert len(m) == 6 * int((np.load(out / "panel.npz")["data"][69:, :, 1] == 0).sum())
    rows = []
    for name, group in dict(
        all=np.zeros(len(y)),
        block=n * 1000 + s * 100 + b,
        mechanism=n * 10 + s,
        city=k[i.astype(int), 2],
        date=d,
        sparse=unsupported,
    ).items():
        for val in np.unique(group):
            ok = group == val
            for method, z in [("zero", 0 * y), ("profile", p), ("pool", r)]:
                e = (z[ok] - y[ok]).astype("d")
                rows.append(
                    dict(
                        group=name,
                        key=int(val),
                        method=method,
                        count=len(e),
                        zero=(y[ok] == 0).mean(),
                        mae=abs(e).mean(),
                        signed=e.mean(),
                        rmse=np.sqrt((e**2).mean()),
                        sparse=unsupported[ok].mean(dtype="d"),
                    )
                )
    write("masks", rows)
    return rows[2]["mae"] < rows[1]["mae"]


def group_stats(g, y, p, details):
    # Nonnegative integer codes. Compress calendar keys before aggregation.
    def sums(v):
        return np.bincount(g, weights=v)

    size = np.bincount(g)
    e = p - y
    metrics = dict(
        truth=sums(y),
        absolute=sums(abs(e)),
        error=sums(e),
        square=sums(e * e),
        **{k: sums(x) for k, x in details.items()},
    )
    for i in np.flatnonzero(size):
        n = int(size[i])
        t = metrics["truth"][i]
        yield dict(
            key=int(i),
            n=n,
            truth=t,
            absolute=metrics["absolute"][i],
            wape=ratio(metrics["absolute"][i], t),
            mae=metrics["absolute"][i] / n,
            rmse=np.sqrt(metrics["square"][i] / n),
            bias=ratio(metrics["error"][i], t),
            **{k: metrics[k][i] / n for k in details},
        )


def tier(x):
    return np.searchsorted(np.quantile(x, [1 / 3, 2 / 3]), x, side="left")


def groups(k, a, track):
    i, j, city, _ = k.T
    hist = [a[:c] for c in cuts]

    def rep(x):
        return np.tile(x, 21)

    def byfold(fn):
        return np.concatenate([np.tile(fn(z), 7) for z in hist])

    day = np.repeat(np.arange(69, 90), len(k))
    return dict(
        all=day * 0,
        fold=(day - 69) // 7 + 1,
        date=day,
        dow=(day + 3) % 7,
        horizon=day * 0 + 1 if track == 0 else (day - 69) % 7 + 1,
        store=rep(i),
        product=rep(j),
        city=rep(city),
        volume=byfold(lambda x: tier(x[:, :, 0].mean(0))),
        exposure=byfold(lambda x: tier((x[:, :, 1] > 0).mean(0))),
        activity=byfold(lambda x: tier((x[:, :, 0] > 0).mean(0))),
        zero=(a[69:, :, 0].ravel() == 0).astype(int),
        flags=a[69:, :, 1].ravel().astype(int),
    )


def predictions(m, t):
    return (
        np.concatenate(
            [
                (
                    np.load(out / f"{c}_controls.npy")[:, t, base.index(m)]
                    if m in base
                    else np.load(out / f"{c}_{m}.npy")[:, t]
                )
                for c in cuts
            ]
        )
        .ravel()
        .astype("d")
    )


def intervals(t, y):
    raw = np.array([predictions(m, t) for m in experiments[-3:]])
    l, mid, u = np.sort(raw, axis=0)
    pad = np.repeat(
        [json.loads((out / f"{c}_tuning.json").read_text())["pad"][t] for c in cuts],
        len(y) // 3,
    )
    lo = (l - pad).clip(0)
    hi = u + pad
    info = dict(
        cross=(np.diff(raw, axis=0) < 0).any(0),
        coverage=(lo <= y) & (y <= hi),
        width=hi - lo,
        initial=(l <= y) & (y <= u),
        initialWidth=u - l,
    )
    for j, q in enumerate([0.1, 0.5, 0.9]):
        e = y - raw[j]
        info[f"pin{int(q*100)}"] = np.maximum(q * e, (q - 1) * e)
    return lo, mid, hi, info


def score(k, a):
    passed = masking(k)
    y = a[69:, :, 0].ravel().astype("d")
    rows = []
    for t in range(2):
        groupset = groups(k, a, t)
        lo, mid, hi, info = intervals(t, y)
        for m in base + experiments:
            p = predictions(m, t)
            assert len(p) == len(y) and np.isfinite(p).all() and p.min() >= 0
            for cohort, select in [
                ("observed", slice(None)),
                ("clear", groupset["flags"] == 0),
            ]:
                for name, g in groupset.items():
                    detail = (
                        {f: v[select] for f, v in info.items()} if m == "status" else {}
                    )
                    for item in group_stats(g[select], y[select], p[select], detail):
                        rows.append(
                            dict(
                                task=["rolling", "frozen"][t],
                                cohort=cohort,
                                model=m,
                                group=name,
                                **item,
                            )
                        )
        print("scored", t, flush=True)
    for typ in ["points", "intervals"]:
        write(typ, [r for r in rows if ("coverage" in r) == (typ == "intervals")])

    def stats(m, cohort="observed", group="all"):
        return [
            r
            for r in rows
            if r["model"] == m
            and r["task"] == "rolling"
            and r["cohort"] == cohort
            and r["group"] == group
        ]

    def w(m, cohort="observed"):
        return stats(m, cohort)[0]["wape"]

    assert (
        abs(w("lag7") - 0.436784908456) < 1e-6
        and abs(w("mean7") - 0.351870621167) < 1e-6
    )
    best = min(base, key=lambda m: (w(m), stats(m)[0]["mae"]))
    candidate = (
        "recovered"
        if passed
        and w("recovered", "clear") < w("status", "clear")
        and w("recovered") < w("status")
        else "status"
    )
    wins = sum(
        r["wape"] < b["wape"]
        for r, b in zip(stats(candidate, group="fold"), stats(best, group="fold"))
    )
    chosen = (
        candidate
        if wins >= 2
        and w(candidate) < w(best)
        and abs(stats(candidate)[0]["bias"]) <= abs(stats(best)[0]["bias"])
        else best
    )
    rng = np.random.default_rng(seed)
    sensitivity = {}
    for g in ["store", "fold"]:
        x = stats(candidate, group=g)
        b = stats(best, group=g)
        delta = np.array([v["absolute"] - u["absolute"] for u, v in zip(b, x)])
        den = np.array([u["truth"] for u in x])
        sample = rng.integers(len(x), size=(2000, len(x)))
        sensitivity[g] = np.quantile(
            delta[sample].sum(1) / den[sample].sum(1), [0.025, 0.975]
        ).tolist()
    decision = dict(
        best=best,
        candidate=candidate,
        chosen=chosen,
        wins=int(wins),
        masked=bool(passed),
        delta=sensitivity,
    )
    (report / "decision.json").write_text(json.dumps(decision))
    print(decision)
    write(
        "summary",
        [
            {f: v for f, v in r.items() if f not in info}
            for r in rows
            if r["group"] == "all"
        ],
    )
    cases = []
    lo, mid, hi, _ = intervals(0, y)
    p = predictions(chosen, 0)
    e = abs(p - y)
    for name, i in zip(
        ["typical", "miss", "wide"],
        [abs(e - np.median(e)).argmin(), e.argmax(), (hi - lo).argmax()],
    ):
        d, j = divmod(int(i), len(k))
        cases.append(
            dict(
                case=name,
                day=d + 69,
                store=k[j, 0],
                sku=k[j, 1],
                observed=y[i],
                flags=a[d + 69, j, 1],
                forecast=p[i],
                status_low=lo[i],
                status_mid=mid[i],
                status_high=hi[i],
            )
        )
    write("cases", cases)


if __name__ == "__main__":
    score(*load())
