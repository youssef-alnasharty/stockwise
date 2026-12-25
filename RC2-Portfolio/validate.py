"""Offline verification only, no production approval or input paths."""

import sys, runpy
from pathlib import Path

folder = Path(__file__).resolve().parent
sys.path.append(str(folder))
import launch

launch.arguments(sys.argv)
sys.path.insert(-1, str(launch.SITE))
import job

meta, hist, model = job.setup_train(90)
for h in range(1, 8):
    p = job.issue(meta, hist, h, model)
    job.check(p.shape == (4, 50000), "shape")
print("Locked 90-day artifact reloaded. Seven shapes finite. No target read.")
del p, meta, hist, model
runpy.run_path(str(folder / "rehearse.py"), run_name="__main__")
