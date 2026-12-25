"""Secondary diagnostic. One inner week only, excluded from outer selection."""

from .p3_fit import *
from .p3_score import write
import sys


def compare(name):
    k, a = load()
    mask = hashes(k) % 10 == 0
    k, a = k[mask], a[:69, mask]
    x, cols, y = matrix(k, a, 62, True)
    v = (
        matrix(k, a, 62, False)[0]
        .reshape(7, 2, len(k), -1)[:, 0]
        .reshape(7 * len(k), -1)
    )
    idx = fields(cols, "status")
    x, v = x[:, idx], v[:, idx]
    cat = [j for j, i in enumerate(idx) if cols[i] in cols[:4] + ["dow"]]
    truth = a[62:69, :, 0].ravel().astype("d")
    path = out / ("pilot_" + name)
    if name == "catboost":
        from catboost import CatBoostRegressor
        import pandas as pd

        def frame(x):
            z = pd.DataFrame(x)
            for c in cat:
                z[c] = z[c].astype(int)
            return z

        x, v = frame(x), frame(v)
        model = CatBoostRegressor(
            iterations=48,
            depth=6,
            loss_function="MAE",
            learning_rate=0.1,
            random_seed=seed,
            thread_count=6,
            verbose=False,
            allow_writing_files=False,
            cat_features=cat,
        )
    elif name == "xgboost":
        from xgboost import XGBRegressor

        model = XGBRegressor(
            n_estimators=48,
            max_depth=6,
            n_jobs=6,
            objective="reg:absoluteerror",
            tree_method="hist",
            learning_rate=0.1,
            random_state=seed,
        )
        path = path.with_suffix(".ubj")
    else:
        model = lgb.LGBMRegressor(
            n_estimators=48,
            num_leaves=63,
            n_jobs=6,
            objective="regression_l1",
            learning_rate=0.1,
            random_state=seed,
            verbosity=-1,
            force_col_wise=True,
        )
    t = clock()
    if name == "lightgbm":
        model.fit(x, y, categorical_feature=cat)
    else:
        model.fit(x, y)
    fit_time = clock() - t
    start = clock()
    pred = model.predict(v).clip(0)
    infer = clock() - start
    (model.booster_ if name == "lightgbm" else model).save_model(str(path))
    e = pred - truth
    record(
        "pilot_" + name,
        t,
        fit=fit_time,
        infer=infer,
        bytes=path.stat().st_size,
        sha=sha(path),
        n=len(truth),
        wape=abs(e).sum() / truth.sum(),
        mae=abs(e).mean(),
        rmse=np.sqrt((e**2).mean()),
        bias=e.sum() / truth.sum(),
    )


def baseline_cost():
    k, a = load()
    y = a[:, :, 0]
    result = []
    for i, m in enumerate(base):
        t = clock()
        for c in cuts:
            for j in range(7):
                for task in range(2):
                    s = y[: c if task else c + j]
                    h = j + 1 if task else 1
                    if i == 0:
                        p = s[-1].copy()
                    if i == 1:
                        p = s[h - 8].copy()
                    if i == 2:
                        p = s[-7:].mean(0)
                    if i == 3:
                        p = np.median(s[h - 8 :: -7][:4], axis=0)
                    if i == 4:
                        p = s[0]
                        for z in s[1:]:
                            p = 0.3 * p + 0.7 * z
                    assert p.shape == (len(k),)
        result.append(
            dict(
                model=m,
                fit=0,
                infer=clock() - t,
                peakMB=psutil.Process().memory_info().peak_wset / 1e6,
                bytes=0,
            )
        )
    write("baseline_cost", result)


if __name__ == "__main__":
    if sys.argv[1] == "controls":
        baseline_cost()
    else:
        compare(sys.argv[1])
