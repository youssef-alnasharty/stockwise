# Reproduction and verification

Use Windows x64, CPython 3.12 and Node 24.14.0. The analytical lock pins Windows wheel hashes. Browser packages have a separate version lock. The core Python package runs from the repository root because it resolves SQL and configuration relative to that directory.

## Clean checkout

Run in PowerShell from the root. Dependencies and Chromium require network access on first install. No dataset or account is needed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = "1"
python -m pip install --require-hashes -r requirements.lock
python -m pip check
python -c "import stockwise.pipeline, stockwise.warehouse, stockwise.p3, stockwise.inventory, lightgbm"
python -m unittest discover -s tests
python -m unittest stockwise.p3_checks
python -m unittest discover -s RC2-Portfolio
python tools/validate.py
python adapter.py
cd frontend
npm ci
npm run check
npm test
npm run build
cd ..
python -m pip install -r requirements-browser.lock
python -m playwright install chromium --only-shell
python tests/static.py
python tests/parity.py
python tests/release.py
```

The adapter should leave the tracked snapshots unchanged. In a Git checkout use `git diff --exit-code -- frontend/src/generated`. The release test requires an exact match between the new build and the approved HTML. Keep the approved distribution untouched if a build differs. The parity test writes an ignored report under docs. Additional browser checks include `python tests/extended.py` and `python frontend/tests/accessibility.py`. Run `python tests/browser.py` in a scratch copy for the full screenshot matrix.

## Optional historical rebuild

Follow the [training-only pipeline](../PowerBI/README.md) first. Then run these commands from the root to regenerate the historical snapshot, review three dates and validate a full warehouse. Allow additional disk space for local derivatives.

```sh
python tools/prepare_ui.py
python -m stockwise review-v2 --as-of 2024-05-01
python -m stockwise review-v2 --as-of 2024-06-18
python tools/verify_review.py
python -m stockwise.warehouse --warehouse releaseFull --from 2024-03-28 --to 2024-06-25 --as-of 2024-06-25
python tools/verify_warehouse.py --warehouse releaseFull
```

The warehouse version includes the Python source digest. Moving the legacy HTML check to the locally rendered file changed that digest. All ten logical table hashes, source checksums and quality totals matched the archived warehouse. [Version mapping](../config/warehouse.json) preserves both identifiers. The extraction module pins the public version. Run `python -m stockwise.p3` to extract the historical feature panel without fitting any model.

## Evidence boundary

- [Release hashes](evidence-hashes.json) identify public aggregates, generated JSON and distribution files. The [historical manifest](../evidence/manifest.json) also identifies a legacy reference HTML file that is generated locally during the training audit.
- Phase 3 and 4 research modules preserve the experimental logic. Optional engine pilots require separate CatBoost, pandas or XGBoost installations. They are outside the locked verification workflow. The archived development exports require private intermediate arrays to regenerate.
- The [original freeze manifest](../RC2-Portfolio/freeze.json) records the historical execution environment and artifacts. It is provenance, not a checksum list for this edited source distribution. The evaluation launcher and validator are archival code. They are outside the public commands and depend on withheld inputs. No holdout rows, trained weights or authorization files are supplied.
- Synthetic RC2 tests use a deterministic stand-in for the predictor by default. They check contracts, timing, tampering and simulation invariants without fitting a model. The separate aggregate comparison checks the displayed results. These checks cannot independently recompute holdout errors from raw observations.
