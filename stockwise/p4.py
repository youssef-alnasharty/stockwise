"""Train-only, immutable dated replay. Run from project root."""

from pathlib import Path
import csv
import hashlib
import itertools
import json
import tempfile
import numpy as np
from .inventory import State, positive, proposal, step, score, ratio

SOURCE = Path("build/p3/run")
OUT = Path("build/p4")
CONFIG = json.loads(Path("config/p4.json").read_text())
GRID = json.loads(Path("config/protocol.json").read_text())["scenarios"]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def replay(y, path, life, lead, policy, status, penalty=2, disposal=1):
    zero = np.zeros(y.shape[1])
    state = State((zero,) * life, (zero,) * (lead + 2))
    totals = {}
    daily = []
    for d in range(55, 90):
        hist = path["history"][d - 7 : d]
        level = hist.mean(0)
        rule = "MA7" if d < 69 else policy
        if rule == "Status":
            level = status[d - 69]
        q = proposal(state, level, lead, level * 0.5 if rule == "Buffer" else 0)
        if rule == "Fixed":
            q = y[62:69].mean(0)
        if rule == "Lag7":
            q = hist[lead - 1]
        if rule == "Quantile":
            q = np.quantile(
                path["history"][d - 28 : d],
                penalty / (penalty + disposal),
                axis=0,
                method="inverted_cdf",
            )
        extra = level * 2 if d == 69 and path["name"] == "opening" else 0
        if d == 69:
            totals["opening"] = sum(state.lots) + extra
        delay = 2 if d + lead - 1 == 76 and path["name"] == "delay" else 0
        state, row = step(state, q, lead + delay, path["truth"][d], extra)
        if d >= 69:
            for k, v in row.items():
                totals[k] = totals.get(k, 0) + v
            daily.append(
                dict(day=d - 68, **{k: float(v.sum()) for k, v in row.items()})
            )
    totals.update(end=sum(state.lots), pending=sum(state.pipeline))
    return totals, daily


def run():
    if digest(SOURCE / "panel.npz") != CONFIG["panel"]:
        raise ValueError("stale or revised train panel")
    z = np.load(SOURCE / "panel.npz")
    keys = z["keys"]
    y = positive(z["data"][:, :, 0].astype(float))
    flags = z["flags"].any(2)
    if y.shape != (90, 50000) or len(np.unique(keys[:, :2], axis=0)) != 50000:
        raise ValueError("incomplete")
    if CONFIG["cutoff"] != "2024-06-25" or CONFIG["version"] != "P4.1":
        raise ValueError("unknown release")
    if any(
        digest(SOURCE / f"{n}_status.npy") != CONFIG["challenger"][str(n)]
        for n in (69, 76, 83)
    ):
        raise ValueError("challenger changed, retain last qualified MA7 release")
    status = positive(
        np.concatenate(
            [np.load(SOURCE / f"{c}_status.npy")[:, 0] for c in (69, 76, 83)]
        )
    )
    if status.shape != (21, 50000):
        raise ValueError("challenger incomplete")
    stores, ix = np.unique(keys[:, 0], return_inverse=True)
    rng = np.random.default_rng(CONFIG["seed"])
    draws = rng.integers(len(stores), size=(500, len(stores)))
    results, trace = [], []
    for name in CONFIG["paths"]:
        truth, history = y.copy(), y.copy()
        if name == "extra25":
            for d in range(69, 90):
                truth[d] += flags[d] * y[d - 7 : d].mean(0) * 0.25
        if name == "volatile":
            truth[69:] *= rng.choice([0.5, 1.5], size=y[69:].shape)
        if name == "spike":
            truth[78] *= 3
        if name == "mask50":
            history[69:] *= np.where(flags[69:], 1, 0.5)
        path = dict(name=name, truth=truth, history=history)
        physical = (
            itertools.product(GRID["lifetimes_days"], GRID["lead_times_days"])
            if name == "observed"
            else [(2, 1)]
        )
        for life, lead in physical:
            print(name, life, lead, flush=True)
            cache = {}
            prices = (
                itertools.product(GRID["shortage_penalty"], GRID["disposal_penalty"])
                if name == "observed"
                else [(2, 1)]
            )
            for a, b in prices:
                group = []
                for rule in CONFIG["policies"]:
                    if rule == "Quantile" and (life, lead) != (1, 1):
                        continue
                    if rule == "Status" and (lead != 1 or name == "mask50"):
                        continue
                    if rule not in cache or rule == "Quantile":
                        cache[rule] = replay(y, path, life, lead, rule, status, a, b)
                    t, days = cache[rule]
                    h = 0.5 if name == "holding" else 0.1
                    o = 0.2 if name == "ordering" else 0
                    u = int(name == "terminal")
                    cost = (
                        a * t["unmet"]
                        + b * t["expired"]
                        + h * t["closing"]
                        + o * t["ordered"]
                        + u * (t["end"] + t["pending"])
                    )
                    if rule == "MA7":
                        ref = cost
                    changes = np.bincount(ix, weights=cost - ref)
                    lo, hi = np.quantile(changes[draws].sum(1), [0.025, 0.975])
                    spec = dict(
                        path=name,
                        life=life,
                        lead=lead,
                        shortage=a,
                        waste=b,
                        policy=rule,
                    )
                    s = {k: float(v.sum()) for k, v in t.items()}
                    daily = [
                        dict(
                            **spec,
                            **r,
                            cost=a * r["unmet"]
                            + b * r["expired"]
                            + h * r["closing"]
                            + o * r["ordered"]
                            + (u * (s["end"] + s["pending"]) if r["day"] == 21 else 0),
                        )
                        for r in days
                    ]
                    trace.extend(daily)
                    group.append(
                        dict(
                            **spec,
                            **s,
                            **score(s, 1050000),
                            cost=cost.sum(),
                            delta=changes.sum(),
                            relative=ratio(changes.sum(), ref.sum()),
                            low=lo,
                            high=hi,
                            worstDay=max(r["cost"] for r in daily),
                        )
                    )
                for rank, r in enumerate(sorted(group, key=lambda x: x["cost"]), 1):
                    r["rank"] = rank
                    r["frontier"] = not any(
                        q["cost"] < r["cost"]
                        and q["fill"] >= r["fill"]
                        and q["wasteRate"] <= r["wasteRate"]
                        for q in group
                    )
                    results.append(r)
    last_full = z["flags"][-7:].all(2).sum(0)
    alerts = []
    for i, (store, sku, *_) in enumerate(keys):
        history = y[-7:, i]

        risk = bool(last_full[i] >= 5)
        if flags[-7:, i].any():
            alerts.append(
                dict(
                    key=f"20240625-{store}-{sku}-P4.1",
                    store=store,
                    sku=sku,
                    mean7=history.mean(),
                    state="review" if risk or not history.sum() else "sandbox",
                    drift=abs(history.sum() - y[-14:-7, i].sum())
                    > max(1, y[-14:-7, i].sum()),
                    outcome="pending",
                )
            )
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        p = Path(tmp)
        for k, rows in [("comparison", results), ("daily", trace), ("alerts", alerts)]:
            write(p / (k + ".csv"), rows)
        (p / "manifest.json").write_text(
            json.dumps({f.name: digest(f) for f in sorted(p.iterdir())}, indent=2)
        )
        dest = OUT / "2024-06-25"
        if dest.exists():
            if any(digest(f) != digest(dest / f.name) for f in p.iterdir()):
                raise ValueError("changed batch, use a new release")
            print("identical replay")
        else:
            p.rename(dest)


if __name__ == "__main__":
    run()
