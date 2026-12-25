"""Generate comparable tables directly from the review ledger."""

from .p3_export import *

docs = ROOT / "docs/phase3"


def table(header, rows):
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return f"{v:.5f}"
        return str(v)

    def line(row):
        return "| " + " | ".join(map(fmt, row)) + " |"

    return "\n".join(map(line, [header, ["---"] * len(header), *rows]))


def build():
    data = read("points") + read("intervals")
    lookup = {
        (r["task"], r["cohort"], r["model"], r["group"], int(r["key"])): r for r in data
    }

    def get(m, g="all", i=0, t="rolling", c="observed"):
        return lookup[t, c, m, g, i]

    def values(r, *cols):
        return [float(r[col]) if r[col] else "NA" for col in cols]

    def point(r):
        return values(r, "wape", "mae", "rmse", "bias")

    allm = base + experiments
    text = [
        "# Experiment report | P3",
        "All ratios are fractions. Quantile heads are included for diagnostics only. Full details and group-level denominators are in [the result folder](../../build/p3/run/results).",
    ]
    for t in ["rolling", "frozen"]:
        text += [
            "## " + t.title(),
            table(
                [
                    "Model",
                    "WAPE",
                    "MAE",
                    "RMSE",
                    "Bias",
                    "Clear WAPE",
                    "Fold 1",
                    "Fold 2",
                    "Fold 3",
                ],
                [
                    [
                        m,
                        *point(get(m, t=t)),
                        *values(get(m, t=t, c="clear"), "wape"),
                        *[float(get(m, "fold", i, t)["wape"]) for i in [1, 2, 3]],
                    ]
                    for m in allm
                ],
            ),
        ]
    text += [
        "## Quantile scoring for status",
        "Raw pinball at 10%, 50%, 90%. Crossing precedes sorting. Initial coverage uses sorted bounds. Calibrated coverage and width use historical padding.",
        table(
            [
                "Task",
                "Cohort",
                "Pin10",
                "Pin50",
                "Pin90",
                "Cross",
                "Initial",
                "Coverage",
                "Width",
            ],
            [
                [
                    t,
                    c,
                    *values(
                        get("status", t=t, c=c),
                        "pin10",
                        "pin50",
                        "pin90",
                        "cross",
                        "initial",
                        "coverage",
                        "width",
                    ),
                ]
                for t in ["rolling", "frozen"]
                for c in ["observed", "clear"]
            ],
        ),
    ]
    masks = read("masks")
    text += [
        "## Controlled masking",
        "Each mechanism has 601,623 blocks. Signed error is estimate minus hidden quantity.",
        table(
            ["Hours", "Timing", "Method", "Zero share", "MAE", "Signed", "RMSE"],
            [
                [
                    int(r["key"]) // 10,
                    "suffix" if int(r["key"]) % 10 else "interior",
                    r["method"],
                    *values(r, "zero", "mae", "signed", "rmse"),
                ]
                for r in masks
                if r["group"] == "mechanism"
            ],
        ),
    ]
    text += [
        "## Three outer fits combined",
        "Seconds across three folds. Inference covers 2.1 million pair predictions per method across both tasks. Peak MB is the cumulative process watermark. Bytes sum the three artifacts. Rules use historical arrays with zero fitted parameters.",
        table(
            ["Model", "Fit s", "Infer s", "Peak MB", "Bytes"],
            [
                [r["model"], *values(r, "fit", "infer", "peakMB"), r["bytes"]]
                for r in read("baseline_cost") + read("cost")
            ],
        ),
    ]
    pilots = [
        e
        for e in map(json.loads, (out / "events.jsonl").read_text().splitlines())
        if e["name"].startswith("pilot_")
    ]
    assert len(pilots) == 3
    text += [
        "## Inner engine diagnostic",
        "See [scope and unequal feature encodings](engines.md). 35,287 May 29–June 4 predictions per engine. CPU times are workload dependent.",
        table(
            [
                "Engine",
                "WAPE",
                "MAE",
                "RMSE",
                "Bias",
                "Fit s",
                "Infer s",
                "Peak MB",
                "Bytes",
            ],
            [
                [
                    e["name"],
                    *point(e),
                    e["fit"],
                    e["infer"],
                    e["peakRSS"] / 1e6,
                    e["bytes"],
                ]
                for e in pilots
            ],
        ),
    ]
    (docs / "EXPERIMENT_REPORT.md").write_text("\n\n".join(text), encoding="utf8")
    text = [
        "# Error analysis | P3",
        "Ratios are fractions. Within-fold training tiers use codes 0–2 in ascending order. Target flags and zero outcomes are post-hoc strata only. Intervals belong to status. Complete per-key results are in [points](../../build/p3/run/results/points.csv) and [status](../../build/p3/run/results/intervals.csv).",
    ]
    for g in [
        "fold",
        "city",
        "volume",
        "activity",
        "exposure",
        "zero",
        "flags",
        "dow",
        "horizon",
        "store",
        "product",
    ]:
        t = "frozen" if g == "horizon" else "rolling"
        ids = [
            i
            for task, c, m, group, i in lookup
            if task == t and c == "observed" and m == "status" and group == g
        ]
        if g in ["store", "product"]:
            ids = sorted(ids, key=lambda i: -float(get("mean7", g, i)["absolute"]))[:10]
        text += [
            "## "
            + g.title()
            + (
                " by absolute error contribution, top ten"
                if g in ["store", "product"]
                else " · " + t
            ),
            table(
                [
                    "Key",
                    "N",
                    "Mean7 WAPE",
                    "MAE",
                    "RMSE",
                    "Bias",
                    "Status WAPE",
                    "MAE",
                    "RMSE",
                    "Bias",
                    "Coverage",
                ],
                (
                    [
                        [
                            i,
                            get("status", g, i, t)["n"],
                            *point(get("mean7", g, i, t)),
                            *point(get("status", g, i, t)),
                            *values(get("status", g, i, t), "coverage"),
                        ]
                        for i in sorted(ids)
                        if g not in ["store", "product"]
                    ]
                    if g not in ["store", "product"]
                    else [
                        [
                            i,
                            get("status", g, i)["n"],
                            *point(get("mean7", g, i)),
                            *point(get("status", g, i)),
                            *values(get("status", g, i), "coverage"),
                        ]
                        for i in ids
                    ]
                ),
            ),
        ]
    cases = read("cases")
    text += [
        "## Failure review",
        "Day index starts March 28 at zero. Typical is the closest absolute error to the pooled median. Miss ranks absolute error. Wide ranks interval width.",
        table(
            list(cases[0]),
            [
                [round(float(v), 5) if j else v for j, v in enumerate(r.values())]
                for r in cases
            ],
        ),
    ]
    (docs / "ERROR_ANALYSIS.md").write_text("\n\n".join(text), encoding="utf8")


if __name__ == "__main__":
    build()
