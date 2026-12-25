"""Independent feature boundary and saved-model checks on all outer folds."""

from .p3_fit import *
from .p3_score import predictions
import sys


def audit():
    k, a = load()
    ids = np.arange(0, len(k), 197)
    k, a = k[ids], np.ascontiguousarray(a[:, ids])
    for c in cuts:
        for stop in [c - 7, c]:
            mutated = a.copy()
            mutated[stop:] = 123456
            u = matrix(k, a, stop, True)
            v = matrix(k, mutated, stop, True)
            np.testing.assert_array_equal(u[0], v[0])
            np.testing.assert_array_equal(u[2], v[2])
        for mode in experiments:
            model = lgb.Booster(model_file=str(out / f"{c}_{mode}.txt"))
            artifact = np.load(out / f"{c}_{mode}.npy")
            for t in [0, 1]:
                test = []
                for i in range(7):
                    end, h = (c, i + 1) if t else (c + i, 1)
                    b = a.copy()
                    b[end:] = -123456
                    x = features(k, b, end, h)
                    np.testing.assert_array_equal(x["lag1"], a[end - 1, :, 0])
                    np.testing.assert_array_equal(x["match"], a[c + i - 7, :, 0])
                    np.testing.assert_allclose(
                        x["mean7"], a[end - 7 : end, :, 0].mean(0)
                    )
                    test.append(np.column_stack([x[n] for n in model.feature_name()]))
                    if mode == "status":
                        expected = np.load(out / f"{c}_controls.npy")[i, t][:, ids]
                        np.testing.assert_allclose(
                            controls(b[:, :, 0], end, h), expected, atol=1e-6
                        )
                p = model.predict(np.vstack(test), num_threads=2).clip(0)
                np.testing.assert_array_equal(p, artifact[:, t][:, ids].ravel())
        print("Mutation and model reload OK", c, len(ids))
    # Replace every same-day quantity, leave eligibility immutable, run all mask mechanisms.
    z = np.load(out / "panel.npz")
    y, f = z["sales"][:, ids], z["flags"][:, ids]
    import tempfile
    from . import p3

    with tempfile.TemporaryDirectory(dir=out) as td:
        p3.out = Path(td)
        try:
            recover(k, y, f)
            first = np.load(p3.out / "masks.npy")
            for d in cuts:
                new = y.copy()
                new[d:] += 25
                recover(k, new, f)
                second = np.load(p3.out / "masks.npy")
                ok = first[:, 1] == d
                assert ok.any() and np.all(second[ok, 5] > first[ok, 5])
                np.testing.assert_array_equal(first[ok, 6:], second[ok, 6:])
        finally:
            p3.out = out
    print("Hidden labels isolated")
    for e in map(json.loads, (out / "events.jsonl").read_text().splitlines()):
        if "sha" in e and not e["name"].startswith("pilot_"):
            assert e["sha"] == sha(out / (e["name"] + ".txt"))


def repeat():
    original = out.parent / "run"
    assert out != original
    for file in ["panel.npz", "masks.npy", "extra.npy", "recovery.json"]:
        assert sha(original / file) == sha(out / file), file
    k, a = load()
    for c in cuts:
        leaves = json.loads((original / f"{c}_tuning.json").read_text())["leaves"]
        data = matrix(k, a, c, True)
        v = matrix(k, a, c, False)[0]
        p = fit(data, v, "status", leaves, f"{c}_status")
        np.testing.assert_array_equal(p, np.load(original / f"{c}_status.npy"))
        assert sha(out / f"{c}_status.txt") == sha(original / f"{c}_status.txt")
        del data, v
        print("Reproduced", c, flush=True)


if __name__ == "__main__":
    if "--repeat" in sys.argv:
        repeat()
    else:
        audit()
