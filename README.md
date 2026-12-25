# StockWise

StockWise is an offline retail analytics workspace for investigating stockout flags, comparing sales forecasts and testing replenishment assumptions. It combines a Python and DuckDB pipeline, a React application and a Power BI report.

**[Live demo](https://youssef-alnasharty.github.io/stockwise/)** · [Overview](https://youssef-alnasharty.github.io/stockwise/#overview) · [Model monitoring](https://youssef-alnasharty.github.io/stockwise/#monitoring) · [Scenario simulator](https://youssef-alnasharty.github.io/stockwise/#simulator)

[![Verify StockWise](https://github.com/youssef-alnasharty/stockwise/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/youssef-alnasharty/stockwise/actions/workflows/ci.yml)

![StockWise 3.1 inventory overview with availability indicators and a case to investigate](docs/images/overview.png)

## Project overview

Across **50,000 store–SKU pairs**, a seven-day moving average reduced rolling forecast error by **17.22% relative to last week’s sales** on a seven-day holdout. LightGBM achieved the lowest WAPE. A separate inventory simulation showed why a better fill rate alone can be misleading.

## Business problem

A store records no sales for a product. Did demand disappear, or was the product unavailable? StockWise helps an analyst check the timing, compare other stores and decide what evidence to request before changing an order.

## Product demo

Download [the standalone HTML](publish/index.html) using **Download raw file** on GitHub, then open it in a browser. Keep the [attribution](publish/NOTICE.md) and [third-party notices](publish/THIRD_PARTY_NOTICES.txt) with redistributed copies.

1. Open **Inventory explorer** and look up store 636, SKU 751. Flagged hours rose from 3 to 112 across consecutive weeks.
2. Check the [peer comparison](docs/REVIEW_2.1.md). Every sampled store for this SKU had a full week of flags. Verify listing status and receipts before treating the change as a local shortage.
3. In **Model monitoring**, select Final Holdout and Rolling. Then open **Scenario simulator** and compare MA7 with Buffer.

## Key results

| Measured on recorded sales | Result |
| --- | ---: |
| [Historical panel](evidence/quality.json) | 4,500,000 pair-days · 72,000,000 monitored hourly slots |
| Network | 898 stores · 865 products · 18 cities |
| [Final holdout](aggregates/FINAL_EVALUATION.md) | 350,000 observations |
| Lag7 rolling WAPE | 42.88% |
| MA7 rolling WAPE | 35.49% |
| MA7 aggregate bias | +0.49% |
| LightGBM Status rolling WAPE | **33.82%** |

**Simulated outcome** — Across [252 policy–scenario combinations](aggregates/final/grid.csv), Buffer met all three improvement criteria in **0 of 54** matched scenarios. Costs are hypothetical points. No financial savings were measured.

## Screenshots

| Inventory explorer | Forecast evaluation |
| --- | --- |
| ![Inventory explorer](docs/images/inventory.png) | ![Forecast evaluation](docs/images/monitoring.png) |
| Inventory simulation | Dark mode |
| ![Simulation](docs/images/simulator.png) | ![Dark forecast view](docs/images/dark.png) |

<details>
<summary>Mobile experience</summary>

<img src="docs/images/mobile.png" alt="Inventory overview at 390 pixels" width="320">

</details>

## Architecture

```mermaid
flowchart LR
  A[Locked training split] --> B[Python checks and DuckDB SQL]
  B --> C[Versioned warehouse]
  B --> D[Historical exports]
  D --> E[Power BI Desktop]
  C --> F[Forecast experiments]
  F --> G[Model selection]
  G --> H[Archived holdout and simulation summaries]
  H --> I[Offline adapter]
  D --> J[Historical snapshot]
  I --> K[React single-file app]
  J --> K
```

The [architecture notes](docs/architecture.md) map each stage to its code and explain which inputs are distributed.

## Data pipeline

The pipeline checks the pinned SHA-256, validates each daily record and reconciles hourly totals. The overview uses 24-hour sales. Weekly review and forecasting use 06:00 inclusive to 22:00 exclusive. All quantities retain the dataset’s normalized scale. See the [input contract](docs/DATA.md).

## Data warehouse

DuckDB separates daily facts, hourly exposure and dimensions. Dated loads support corrections and rollback. The [data dictionary](docs/WAREHOUSE_DICTIONARY.md) describes table grains and keys. The [SQL](sql/08_warehouse.sql) defines the transformations.

## Forecasting methodology

Each forecast uses completed history. Rolling forecasts update daily. Frozen forecasts issue all seven horizons from one close. WAPE divides total absolute error by total observed volume. Bias divides the signed sum of forecast minus observed sales by that same volume.

## Censored demand

Flags can coexist with recorded sales. [3,609,738 overlapping synthetic masking trials](aggregates/selection/masks.csv) hid blocks within clear windows to test recovery methods against known sales. Trials share observations. Actual demand during stockouts remains unknown.

## Model selection

The [development rule](docs/phase3/design.md) required better rolling WAPE in at least two folds, equal support and no increase in absolute pooled bias. LightGBM Status improved WAPE but increased absolute bias versus MA7. **MA7 was selected before final scoring.** See the [experiments](docs/phase3/EXPERIMENT_REPORT.md), [selection record](aggregates/selection/decision.json) and [model card](aggregates/FINAL_MODEL_CARD.md).

## Final holdout evaluation

From 26 June through 2 July 2024, all four methods covered every pair each day. Status had the lowest rolling WAPE. MA7 passed its predefined comparison against Lag7. The relative reduction uses unrounded errors. The [protocol](RC2-Portfolio/PROTOCOL.md) specifies 2,000 paired store bootstrap resamples, keeping all dates and products together within each sampled store. [Final results and intervals](aggregates/FINAL_EVALUATION.md)

## Inventory simulation

Buffer targets 1.5 times the MA7 level. It needed lower cost, at least equal fill and no higher waste together in every matched scenario. In the primary scenario, fill improved and cost fell, but waste rose from 2.35% to 5.67%. The simulation supports comparison only. [Assumptions and decision rule](docs/simulation.md)

## Power BI

![Power BI network report](docs/images/01-Network.jpg)

The [Power BI project](PowerBI/README.md) includes the report definition, measures and semantic model. Generate eight historical files and set `HistoricalFolder` before refreshing.

## Tech stack

Python 3.12, DuckDB SQL, NumPy, LightGBM, Power Query, DAX, React, TypeScript, Vite, ECharts and Playwright.

## Local setup

Open `publish/index.html` directly or serve the approved folder locally from the repository root.

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory publish
```

Visit `http://127.0.0.1:8000/`. For development, use Node 24 and the checked-in snapshots.

```sh
cd frontend
npm ci
npm run dev
```

## Testing

From the repository root in an activated Windows x64 Python 3.12 environment, run the following commands.

```sh
python -m pip install --require-hashes -r requirements.lock
python -m unittest discover -s tests
python -m unittest stockwise.p3_checks
python -m unittest discover -s RC2-Portfolio
python tools/validate.py
cd frontend
npm run check
npm test
npm run build
```

Run `npm ci` in `frontend` first. The [CI workflow](.github/workflows/ci.yml) uses synthetic fixtures and archived summaries.

## Reproducibility

Follow the [clean build and verification guide](docs/reproduction.md) for pinned dependencies, browser checks and optional training-split processing. The public workflow rebuilds the interface and verifies saved results without retraining or accessing individual holdout records. [Static deployment instructions](docs/deployment.md)

## Limitations

One test week cannot establish seasonal stability. Pooled errors can conceal city-level differences. Stock age, supply constraints and true lost demand are unavailable. This is an independent portfolio study with no commercial client or production deployment. [Detailed limitations](aggregates/FINAL_LIMITATIONS.md)

## Dataset attribution

[Dingdong-Inc, FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). StockWise derives aggregates, diagnostics and simulations. See [NOTICE](NOTICE.md) for the dataset revision, paper and attribution. The data license does not cover application code.
