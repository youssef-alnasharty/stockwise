"""One immutable input. No eval download path in phase 1."""

import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "source.lock.json").read_text())
TRAIN = LOCK["files"]["train"]
RAW = ROOT / "data/raw/train.parquet"
URL = f"https://huggingface.co/datasets/{LOCK['dataset']}/resolve/{LOCK['revision']}/{TRAIN['path']}?download=true"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify(path):
    if path.stat().st_size != TRAIN["bytes"] or sha(path) != TRAIN["sha256"]:
        raise ValueError(
            f"Input mismatch: {path}. Preserve the file separately and check source.lock.json."
        )


def fetch(path=RAW):
    if path.exists():
        verify(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        stage = Path(tmp.name)
    try:
        with (
            urllib.request.urlopen(URL, timeout=150) as response,
            stage.open("wb") as out,
        ):
            shutil.copyfileobj(response, out)
        verify(stage)
        if path.exists():
            verify(path)
        else:
            os.replace(stage, path)
    finally:
        stage.unlink(missing_ok=True)
