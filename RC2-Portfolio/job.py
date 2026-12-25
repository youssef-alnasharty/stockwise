from simulation import *
import psutil, time


def memory():
    info = psutil.Process().memory_info()
    if hasattr(info, "peak_wset"):
        return dict(peakBytes=info.peak_wset, metric="Windows peak working set")
    return dict(rssBytes=info.rss, metric="current RSS at completion")


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def hashes(out):
    return {p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}


def once(out, label, setup, source, proof=None, post=lambda: None):
    start = time.perf_counter()
    out.mkdir(parents=True)
    stage = "start"
    try:
        save(out / "start.json", dict(utc=utc(), run=label, proof=proof))
        stage = "history and artifact"
        meta, hist, model = setup()
        cut = len(hist)
        stage = "data contract"
        _, future, q = read(*source(), cut, meta)
        save(out / "contract.json", q)
        stage = "forecast"
        a, p, ledger = predict(meta, hist, future, model, out)
        stage = "metrics"
        report = scorecard(meta, a, cut, p, out)
        stage = "simulation"
        report.update(
            grid(meta, a[:, :, 0].astype(float), cut, p["rolling"][:, 3], out)
        )
        stage = "verification"
        post()
        check(
            json.loads((out / "issues.json").read_text()) == ledger,
            "issue index changed",
        )
        for k, v in ledger.items():
            check(sha(out / k) == v, "seal")
        save(
            out / "report.json",
            dict(run=label, selected="MA7", use="comparison only", **report),
        )
        save(
            out / "complete.json",
            dict(
                utc=utc(),
                seconds=time.perf_counter() - start,
                **memory(),
                hashes=hashes(out),
            ),
        )
    except BaseException as e:
        save(
            out / "failure.json",
            dict(
                utc=utc(),
                stage=stage,
                error=type(e).__name__,
                detail=str(e)[:500] if isinstance(e, ValueError) else "",
                hashes=hashes(out),
            ),
        )
        raise


def setup_train(cut):
    meta, a, q = read(TRAIN, LOCK["files"]["train"])
    check(q == json.loads((HERE / "train.json").read_text()), "train transform")
    p = HERE / f"status{cut}.txt"
    model = load_model(meta, a[:cut], p, json.loads(p.with_suffix(".json").read_text()))
    return meta, a[:cut].copy(), model
