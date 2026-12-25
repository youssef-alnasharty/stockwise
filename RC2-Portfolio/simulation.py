from forecast import *
from inventory import State, step, score, proposal
from itertools import product


def path(y, cut, status, life, lead, rule, a, b):
    zero = np.zeros(y.shape[1])
    state = State((zero,) * life, (zero,) * lead)
    totals = {}
    daily = []
    for d in range(cut - 14, len(y)):
        hist = y[d - 7 : d]
        level = hist.mean(0)
        policy = "MA7" if d < cut else rule
        if d == cut:
            totals["opening"] = sum(state.lots)
            totals["inbound"] = sum(state.pipeline)
        if policy == "Status":
            level = status[d - cut]
        order = proposal(state, level, lead, level * 0.5 if policy == "Buffer" else 0)
        if policy == "Lag7":
            order = hist[lead - 1]
        if policy == "Fixed":
            order = y[cut - 7 : cut].mean(0)
        if policy == "Quantile":
            order = np.quantile(
                y[d - 28 : d], a / (a + b), axis=0, method="inverted_cdf"
            )
        state, row = step(state, order, lead, y[d])
        for val in (*row.values(), *state.lots, *state.pipeline):
            positive(val)
        if d >= cut:
            for k, v in row.items():
                totals[k] = totals.get(k, 0) + v
            daily.append(dict(day=date(d), **{k: v.sum() for k, v in row.items()}))
    totals.update(end=sum(state.lots), pending=sum(state.pipeline))
    return totals, daily


def grid(meta, y, cut, status, out):
    ix, draws = draws_for(meta)
    days = len(y) - cut
    check(status.shape == y[cut:].shape, "status coverage")
    rows = []
    trace = []
    wins = 0
    upper = None
    for life, lead in product((1, 2, 3), (1, 2)):
        cache = {}
        for a, b in product((1, 2, 5), (0.5, 1, 2)):
            group = []
            for rule in ("MA7", "Buffer", "Fixed", "Lag7", "Status", "Quantile"):
                if (
                    rule == "Status"
                    and lead != 1
                    or rule == "Quantile"
                    and (life, lead) != (1, 1)
                ):
                    continue
                if rule not in cache or rule == "Quantile":
                    cache[rule] = path(y, cut, status, life, lead, rule, a, b)
                t, daily = cache[rule]
                cost = a * t["unmet"] + b * t["expired"] + 0.1 * t["closing"]
                positive(cost)
                if rule == "MA7":
                    base = cost
                    opening = t["opening"]
                    inbound = t["inbound"]
                check(
                    np.array_equal(t["opening"], opening)
                    and np.array_equal(t["inbound"], inbound),
                    "warmup",
                )
                diff = cost - base
                boot = bootstrap(ix, draws, diff)
                if rule == "MA7":
                    denom = bootstrap(ix, draws, base)
                s = {k: v.sum() for k, v in t.items()}
                spec = dict(life=life, lead=lead, shortage=a, waste=b, policy=rule)
                costs = [
                    a * r["unmet"] + b * r["expired"] + 0.1 * r["closing"]
                    for r in daily
                ]
                trace.extend(dict(**spec, **r, cost=c) for r, c in zip(daily, costs))
                r = dict(
                    **spec,
                    **s,
                    **score(s, len(meta) * days, days),
                    cost=cost.sum(),
                    delta=diff.sum(),
                    relative=ratio(diff.sum(), base.sum()),
                    bounds=ci(boot),
                    relativeBounds=ci(divide(boot, denom)),
                    worstDay=max(costs),
                    worstDate=daily[np.argmax(costs)]["day"]
                )
                group.append(r)

            def dominates(x, z):
                return (
                    None not in (x["fill"], x["wasteRate"], z["fill"], z["wasteRate"])
                    and x["cost"] < z["cost"]
                    and x["fill"] >= z["fill"]
                    and x["wasteRate"] <= z["wasteRate"]
                )

            wins += int(dominates(group[1], group[0]))
            if (life, lead, a, b) == (2, 1, 2, 1):
                upper = group[1]["bounds"][1]
                primary = group
            for rank, r in enumerate(sorted(group, key=lambda x: x["cost"]), 1):
                r.update(
                    rank=rank,
                    frontier=(
                        not any(dominates(x, r) for x in group)
                        if None not in (r["fill"], r["wasteRate"])
                        else None
                    ),
                )
                rows.append(r)
    check(len(rows) == 252 and upper is not None, "grid")

    def flat(r):
        result = r.copy()
        for key in ("bounds", "relativeBounds"):
            result[key + "Low"], result[key + "High"], result[key + "Valid"] = (
                result.pop(key)
            )
        return result

    write(out / "grid.csv", [flat(r) for r in rows])
    write(out / "daily.csv", trace)
    return dict(bufferDominates=wins, robust=wins == 54 and upper < 0, primary=primary)
