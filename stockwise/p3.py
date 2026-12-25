"""Offline Phase 3, exclusive day indices (0 = March 28)."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "6"
from pathlib import Path
from time import perf_counter as clock
import json, hashlib, psutil
import numpy as np
from .warehouse import current, connect, ROOT, sha, TRAIN

home = ROOT / "build/p2/releaseFull"
out = ROOT / "build/p3" / os.getenv("SW_RUN", "run")
out.mkdir(exist_ok=True, parents=True)
version = "9e07f746434814ea345da3a55053f736f2bd39b3dca1ab9cba7cbd47a78ec404"
seed = 26062026
cuts = (69, 76, 83)


def record(name, t, **kw):
    with (out / "events.jsonl").open("a") as f:
        print(
            json.dumps(
                dict(
                    name=name,
                    seconds=clock() - t,
                    peakRSS=psutil.Process().memory_info().peak_wset,
                    **kw,
                )
            ),
            file=f,
        )
    print(name, round(clock() - t, 2), flush=True)


def extract():
    t = clock()
    m = current(home)
    assert m["split"] == "train" and m["data_version"] == version
    with connect(home) as c:
        for d, day in enumerate(sorted(m["days"])):
            part = m["days"][day]
            assert (
                day == str(np.datetime64("2024-03-28") + d)
                and part["source"] == TRAIN["sha256"]
                and not part["correction"]
            )
            a = c.sql(
                f"""select store_id,product_id,city_id,third_category_id,window_sales_norm,flagged,discount,activity_flag,avg_temperature,precpt,
   {','.join(f'{v}[{i}] as {v}{i}' for v in ('hours_sale','hours_stock_status') for i in range(7,23))}
   from fct_pair_day where day_key='{day}' and assumed_available_at=day_key+interval 1 day order by 1,2"""
            ).fetchnumpy()
            k = np.column_stack(list(a.values())[:4])
            if not d:
                keys = k
                assert len(np.unique(k[:, :2], axis=0)) == 50000
                data = np.empty((90, 50000, 6), "f")
                sales = np.empty((90, 50000, 16), "f")
                flags = np.empty(sales.shape, bool)
            assert np.array_equal(k, keys)
            data[d] = np.column_stack(list(a.values())[4:10])
            sales[d] = np.column_stack(list(a.values())[10:26])
            flags[d] = np.column_stack(list(a.values())[26:])
            np.testing.assert_allclose(sales[d].sum(1), data[d, :, 0], atol=0.000002)
            np.testing.assert_array_equal(flags[d].sum(1), data[d, :, 1])
    assert d == 89 and np.isfinite(data).all()
    np.savez(out / "panel", keys=keys, data=data, sales=sales, flags=flags)
    record("verified panel", t, version=version)


def hashes(keys):
    return np.array(
        [
            int.from_bytes(
                hashlib.sha256(f"{seed}/{i}/{j}".encode()).digest()[:4], "little"
            )
            for i, j in keys[:, :2]
        ],
        dtype="int64",
    )


def extra(p, y, f):
    return np.maximum(p - y, 0) * f


def blocks(key, d):
    for n in [2, 4, 8]:
        for suffix in (0, 1):
            start = (
                np.full(len(key), 16 - n)
                if suffix
                else 1 + ((key * 1664525 % 4294967291 + d * 97 + n * 31) % (15 - n))
            )
            yield n, suffix, start


def recover(keys, sales, flags, save=True):
    t = clock()
    # Hold all current quantities outside predictor. Update states after scoring only.
    N, H = sales.shape[1:]
    sums = np.zeros((7, N, H), "f")
    counts = np.zeros_like(sums)
    total = np.zeros_like(sums[0])
    count = total.copy()
    gram = np.eye(4)
    rhs = np.zeros(4)
    corrected = []
    masks = []
    impact = []
    weights = {}
    key = hashes(keys)
    for d, (y, f) in enumerate(zip(sales, flags)):
        j = d % 7
        global_hour = total.sum(0, dtype="d") / count.sum(0, dtype="d").clip(1)
        typical = np.where(count > 0, total / count.clip(1), global_hour).astype("f")
        profile = np.where(counts[j] > 0, sums[j] / counts[j].clip(1), typical)
        x = np.stack(
            [
                profile,
                typical,
                np.broadcast_to(typical.mean(1, keepdims=True), y.shape),
                np.ones_like(y),
            ],
            2,
        )
        if d == 0 or d in range(6, 84, 7):
            beta = np.linalg.solve(gram, rhs).astype("f")
            weights[d] = beta.tolist()
        pred = (x @ beta).clip(0)
        if d >= 69:
            i = np.flatnonzero(~f.any(1))
            for n, s, b in blocks(key[i], d):
                idx = i[:, None], b[:, None] + np.arange(n)
                masks.append(
                    np.column_stack(
                        [
                            i,
                            np.full(len(i), d),
                            np.full(len(i), n),
                            np.full(len(i), s),
                            b + 6,
                            y[idx].sum(1),
                            profile[idx].sum(1),
                            pred[idx].sum(1),
                            (counts[j][idx] == 0).any(1),
                        ]
                    ).astype("f")
                )
            impact.append(
                [
                    d,
                    int(f.sum()),
                    int(((y > 0) & f).sum()),
                    int((f & (counts[j] == 0)).sum()),
                    int(f.all(1).sum()),
                    float(y[f].sum(dtype="d")),
                    *[
                        float(extra(pred * r, y, f).sum(dtype="d"))
                        for r in (0.5, 1, 1.5)
                    ],
                ]
            )
        corrected.append(extra(pred, y, f).sum(1))
        if d < 83:
            z = x[~f].astype("d")
            gram += z.T @ z
            rhs += z.T @ y[~f].astype("d")
        total += y * (~f)
        count += ~f
        sums[j] += y * (~f)
        counts[j] += ~f
    if save:
        np.save(out / "masks", np.concatenate(masks))
        (out / "recovery.json").write_text(
            json.dumps(dict(weights=weights, impact=impact))
        )
        record("hourly crossfit and masks", t)
    return np.array(corrected)


def features(k, a, end, h):
    assert 28 <= end <= len(a) and 1 <= h <= 7
    s, f, discount, activity, temp, rain, lost = a[end - 28 : end].transpose(2, 0, 1)
    x = dict(zip(["store", "sku", "city", "category"], k.T))
    x.update(h=np.full(len(k), h), dow=np.full(len(k), (end + h - 1 + 3) % 7))
    for n in [1, 7, 14, 28]:
        x[f"lag{n}"] = s[-n]
    x["match"] = s[h - 8]
    for n in [7, 14, 28]:
        x[f"mean{n}"] = s[-n:].mean(0)
        x[f"sd{n}"] = s[-n:].std(0)
        x[f"flag{n}"] = f[-n:].mean(0)
        x[f"extra{n}"] = lost[-n:].mean(0)
    x.update(
        flag1=f[-1],
        full=(f[-7:] == 16).mean(0),
        extra1=lost[-1],
        promo=discount[-7:].mean(0),
        active=activity[-7:].mean(0),
        temp=temp[-1],
        rain=rain[-1],
    )
    return x


if __name__ == "__main__":
    extract()
