"""Materialize phase-three review and a compact, city-scoped offline adapter."""

from .p3_score import *


def read(name):
    with (report / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def export():
    k, a = load()
    decision = json.loads((report / "decision.json").read_text())
    selected = decision["chosen"]
    stats = [
        r
        for file in ["points", "intervals"]
        for r in read(file)
        if r["group"] in ("city", "all")
    ]
    masks = read("masks")
    lo, mid, hi, _ = intervals(1, a[69:, :, 0].ravel())
    p = predictions(selected, 1)
    status = predictions("status", 1)
    pack = {}
    for city in [-1, *np.unique(k[:, 2])]:
        group = "all" if city == -1 else "city"

        def match(r):
            return r["group"] == group and (group == "all" or int(r["key"]) == city)

        sample = np.flatnonzero(k[:, 2] == city) if city != -1 else np.arange(len(k))
        train = a[:83, sample, 0].mean(0)
        j = sample[np.argmin(abs(train - np.median(train)))]
        week = np.arange(14, 21) * len(k) + j
        rows = np.column_stack(
            [
                a[83:, j, 0],
                p[week],
                status[week],
                lo[week],
                mid[week],
                hi[week],
                a[83:, j, 1],
            ]
        )
        scores = {}
        for task in ["rolling", "frozen"]:
            for cohort in ["observed", "clear"]:
                sub = {
                    r["model"]: r
                    for r in stats
                    if match(r) and r["task"] == task and r["cohort"] == cohort
                }
                scores[task + cohort] = dict(
                    n=int(sub["status"]["n"]),
                    coverage=float(sub["status"]["coverage"]),
                    width=float(sub["status"]["width"]),
                    models=[
                        [
                            m,
                            *[
                                float(sub[m][f])
                                for f in ["wape", "bias", "mae", "rmse"]
                            ],
                        ]
                        for m in base + experiments[:-3]
                    ],
                )
        masked = [
            [r["method"], float(r["mae"]), float(r["signed"]), int(r["count"])]
            for r in masks
            if match(r)
        ]
        pack[str(city)] = dict(
            scores=scores,
            masked=masked,
            example=k[j, :3].tolist(),
            week=rows.round(5).tolist(),
            extra=float(a[69:, sample, 6].sum(dtype="d")),
        )
    payload = dict(selected=selected, cities=pack)
    (out / "p3.json").write_text(
        json.dumps(payload, allow_nan=False)
    )
    events = [json.loads(l) for l in (out / "events.jsonl").read_text().splitlines()]
    summary = []
    for mode in experiments:
        subset = [e for e in events if e["name"].endswith("_" + mode)]
        summary.append(
            dict(
                model=mode,
                fit=sum(e["fit"] for e in subset),
                infer=sum(e["infer"] for e in subset),
                peakMB=max(e["peakRSS"] for e in subset) / 1e6,
                bytes=sum(e["bytes"] for e in subset),
            )
        )
    write("cost", summary)
    # Local additive TreeSHAP on sampled held-out predictions only.
    explanations = []
    for c in cuts:
        idx = np.argsort(hashes(k))[:256]
        x = {n: v[idx] for n, v in features(k, a, c, 1).items()}
        model = lgb.Booster(model_file=str(out / f"{c}_status.txt"))
        names = model.feature_name()
        phi = model.predict(
            np.column_stack([x[n] for n in names]), pred_contrib=True, num_threads=4
        )
        np.testing.assert_allclose(
            phi.sum(1).clip(0), np.load(out / f"{c}_status.npy")[0, 0, idx], atol=1e-7
        )
        for n, v in zip(names, abs(phi[:, :-1]).mean(0)):
            explanations.append(dict(cut=c, feature=n, mean_abs_shap=v))
    write("explanations", explanations)


if __name__ == "__main__":
    export()
