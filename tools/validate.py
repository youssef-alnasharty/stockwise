"""Check tracked public files and archived data without reading raw inputs."""
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parents[1]
os.chdir(root)
if not __debug__:
    raise RuntimeError("Run without -O to enable checks")
if (root / ".git").exists():
    paths = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")[:-1]
else:
    paths = []
    for directory, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in {
            "node_modules", ".venv", "build", "dist", "__pycache__", "data", "Historical"
        }]
        paths.extend((Path(directory) / f).as_posix() for f in files)
names = set(paths)
links = 0
patterns = [
    r"(?i)[a-z]:[\\/]+(?:users|stockwise[_]codex|program files)[\\/]",
    r"(?i)/(?:home|users)/[\w.-]+/", r"(?i)stockwise[_]codex[_]v2",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"AKIA[A-Z0-9]{16}",
    r"gh[pousr]_[a-zA-Z0-9_]{30,}", r"github_pat_[\w]{40,}",
    r"sk-[A-Za-z0-9_-]{36,}", r"(?i)https?://[^\s/:]+:[^\s/@]+@",
    r"""(?i)(?:password|api[_-]?key|access[_-]?token)\s*[:=]\s*["'][^\s"']{8,}["']""",
]
for name in paths:
    f = Path(name)
    assert not set(f.parts) & {"data", "node_modules", "dist", "__pycache__", "Historical", "build"}, f
    assert f.suffix.lower() not in {".abf", ".parquet", ".npy", ".npz", ".zip", ".pbix", ".pem", ".key"}, f
    assert f.name != "localSettings.json" and not f.name.startswith(".env"), f
    assert f.stat().st_size < 10_000_000 and not f.is_symlink(), f
    if f.suffix in {".jpg", ".png"}:
        assert f.read_bytes().startswith((b"\x89PNG", b"\xff\xd8")), f
        continue
    content = f.read_text(encoding="utf-8-sig")
    for pattern in patterns:
        assert not re.search(pattern, content), (name, pattern)
    if f.suffix in {".json", ".pbip", ".pbir", ".pbism", ".bim"} or f.name == ".platform":
        json.loads(content)
    if f.suffix == ".md":
        for ref in re.findall(r'\]\(([^)]+)\)|<img src="([^"]+)"', content):
            target = "".join(ref).split("#")[0]
            if not target or target.startswith(("http:", "https:")):
                continue
            dest = (f.parent / target).resolve().relative_to(root).as_posix()
            assert dest in names or any(n.startswith(dest + "/") for n in names), (name, target)
            links += 1

def read(file):
    return json.loads(Path(file).read_text(encoding="utf-8-sig"))

def rows(file):
    with Path(file).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))

def sha(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()

for name, checksum in read("config/replay_hashes.json")["source"].items():
    assert sha(name) == checksum, name
assert read("config/warehouse.json")["public_version"] in Path("stockwise/p3.py").read_text()
q = read("evidence/quality.json")
assert [q[k] for k in ("n", "slots", "stores", "products", "cities", "pairs")] == [
    4500000, 72000000, 898, 865, 18, 50000]
assert rows("aggregates/selection/masks.csv")[0]["count"] == "3609738"
assert read("aggregates/selection/decision.json")["chosen"] == "mean7"
r = {x["method"]: x for x in rows("aggregates/final/scores.csv")
     if x["group"] == "all" and x["track"] == "rolling-observed"}
assert len(r) == 4 and all(int(x["rows"]) == 350000 and float(x["coverage"]) == 1 for x in r.values())
assert min(r, key=lambda k: float(r[k]["wape"])) == "Status"
values = [float(r[k]["wape"]) for k in ("MA7", "Lag7", "Status")]
values.extend([float(r["MA7"]["bias"]), 1 - values[0] / values[1]])
assert [round(100 * x, 2) for x in values] == [35.49, 42.88, 33.82, 0.49, 17.22]
assert read("aggregates/final/bootstrap.json")["rolling-observed"]["MA7"]["wape"]["level"][2] == 2000
grid = read("frontend/src/generated/rc2.json")
assert len(grid["grid"]) == 252 and grid["wins"] == 0
model = read("PowerBI/StockWise.SemanticModel/model.bim")["model"]
assert model["expressions"][0]["name"] == "HistoricalFolder"
queries = [str(p["source"]) for t in model["tables"] for p in t["partitions"]]
assert len(queries) == 9 and all("HistoricalFolder" in s and s.count("File.Contents") == 1 for s in queries)
assert {p.name for p in Path("publish").iterdir()} == {"index.html", "NOTICE.md", "THIRD_PARTY_NOTICES.txt"}
assert sha("publish/index.html") == "daacb0ea8909348b443c9204d79e7ab07c2ca6218e1fe8f52245c6911a869a30"
for notice in ("NOTICE.md", "publish/NOTICE.md"):
    text = Path(notice).read_text(encoding="utf8")
    assert "CC BY 4.0" in text and "Dingdong-Inc" in text
for name, checksum in read("docs/evidence-hashes.json").items():
    assert sha(name) == checksum, name
print(f"Validated {len(paths)} files and {links} local links, release, model and aggregate metrics.")
