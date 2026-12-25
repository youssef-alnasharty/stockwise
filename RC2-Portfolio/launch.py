"""Only production entry point. Standard library until external verification."""

from pathlib import Path
import sys, json, hashlib, os, datetime as dt

HERE = Path(__file__).resolve().parent
CUSTODY = HERE.parent / "build/rc2/final"
RUN = "SW-RC2-PORTFOLIO-01"
ENV = HERE.parent / "build/rc/env"
SITE = ENV / "Lib/site-packages"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def environment():
    h = hashlib.sha256()
    for p in sorted(SITE.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            h.update((p.relative_to(SITE).as_posix() + " " + digest(p) + "\n").encode())
    return dict(
        python=sys.version,
        executable=digest(ENV / "Scripts/python.exe"),
        dll=digest(Path(sys.base_prefix) / "python312.dll"),
        packages=h.hexdigest(),
    )


def verify(folder, expected):
    p = folder / "freeze.json"
    require(digest(p) == expected, "manifest drift")
    m = json.loads(p.read_text())
    for k, v in m["files"].items():
        require(digest(folder / k) == v, "changed " + k)
    require(m["environment"] == environment(), "environment drift")


def arguments(args):
    require(
        len(args) == 1
        and sys.flags.isolated
        and sys.flags.no_site
        and sys.flags.dont_write_bytecode
        and not sys.flags.optimize,
        "isolated command only",
    )
    require(
        Path(sys.executable).resolve() == (ENV / "Scripts/python.exe").resolve(),
        "wrong interpreter",
    )


def approval(folder):
    proof = (folder / "approval.txt").read_text(encoding="ascii").splitlines()
    require(len(proof)==3 and proof[0]=="AUTHORIZE "+RUN and len(proof[1])==64, "approval")
    when = dt.datetime.fromisoformat(proof[2])
    require(when <= dt.datetime.now(dt.timezone.utc), "future approval")
    return proof


def source_path(job):
    import urllib.request, shutil
    lock = job.LOCK
    spec = lock["files"]["eval"]
    p = HERE.parent / "data/raw/eval.parquet"
    if not p.exists():
        p = CUSTODY / "eval.parquet"
        url = f"https://huggingface.co/datasets/{lock['dataset']}/resolve/{lock['revision']}/{spec['path']}?download=true"
        with urllib.request.urlopen(url, timeout=150) as response, p.open("xb") as f:
            shutil.copyfileobj(response, f)
    job.verify(p, spec)
    receipt(CUSTODY, "source", dict(file=p.name, **spec))
    return p, spec


def reserve(folder, proof):
    journal = folder / "journal"
    journal.mkdir(exist_ok=True, parents=True)
    out = folder / "runs" / RUN
    require(not out.exists(), "prior output")
    receipt(journal, "reserved", proof)
    return journal, out




def receipt(folder, name, record):
    with (folder / (RUN + "-" + name + ".json")).open("x") as f:
        json.dump(
            dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(), record=record), f
        )
        f.flush()
        os.fsync(f.fileno())


def main():
    arguments(sys.argv)
    proof = approval(CUSTODY)

    def validate():
        require(approval(CUSTODY) == proof, "approval changed")
        verify(HERE, proof[1])

    validate()
    sys.path.extend([str(SITE), str(HERE)])
    import job

    def source():
        validate()
        return source_path(job)

    journal, out = reserve(CUSTODY, proof)
    try:
        job.once(out, RUN, lambda: job.setup_train(90), source, proof, validate)
        receipt(journal, "complete", digest(out / "complete.json"))
    except BaseException as e:
        receipt(
            journal,
            "failed",
            dict(
                error=type(e).__name__,
                failure=(
                    digest(out / "failure.json")
                    if (out / "failure.json").is_file()
                    else None
                ),
            ),
        )
        raise


if __name__ == "__main__":
    main()
