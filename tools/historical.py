"""Stage verified training derivatives for Power BI Desktop."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

root = Path(__file__).resolve().parents[1]
build = root / "build"
weekly = build / "v2.1/2024-06-25"
expected = json.loads((root / "docs/Historical-hashes.json").read_text())
target = root / "Historical"
if target.exists():
    raise FileExistsError("Move the existing Historical directory before staging a new copy.")
with tempfile.TemporaryDirectory(dir=root) as tmp:
    stage = Path(tmp) / "Historical"
    stage.mkdir()
    for name, digest in expected.items():
        source = weekly if name in {"weekly.csv", "sensitivity.csv"} else build
        file = stage / name
        shutil.copyfile(source / name, file)
        with file.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        if actual != digest:
            raise ValueError(f"Review {name} before refresh. SHA-256 {actual} differs from release.")
    stage.rename(target)
print("Verified eight historical inputs.")
