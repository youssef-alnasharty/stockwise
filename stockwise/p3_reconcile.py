"""Independently aggregate the persisted outputs with DuckDB."""

from .p3_export import *
import duckdb


def verify():
    k, a = load()
    with duckdb.connect() as con:
        con.execute("set threads=4")
        y = a[69:, :, 0].astype("d").ravel()
        clear = a[69:, :, 1].ravel() == 0
        for r in read("summary"):
            p = predictions(r["model"], int(r["task"] == "frozen"))
            valid = clear if r["cohort"] == "clear" else np.ones(len(p), bool)
            sel = np.flatnonzero(valid)
            con.register("check_rows", {"y": y[sel], "p": p[sel]})
            row = con.sql(
                "select count(*), sum(abs(p-y))/sum(y), avg(abs(p-y)),sqrt(avg((p-y)^2)),sum(p-y)/sum(y) from check_rows"
            ).fetchone()
            np.testing.assert_allclose(
                row,
                [float(r[c]) for c in ("n", "wape", "mae", "rmse", "bias")],
                rtol=1e-9,
                atol=1e-10,
            )
        for c in cuts:
            b = np.load(out / f"{c}_controls.npy")
            for j in range(7):
                for task in (0, 1):
                    end = c if task else c + j
                    np.testing.assert_allclose(
                        b[j, task, 2],
                        a[end - 7 : end, :, 0].astype("d").mean(0),
                        atol=2e-6,
                    )
                    np.testing.assert_array_equal(b[j, task, 1], a[c + j - 7, :, 0])
    print(
        "68 summary rows independently aggregated and rolling/frozen controls matched"
    )


if __name__ == "__main__":
    verify()
