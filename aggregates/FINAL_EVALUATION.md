# StockWise • Final evaluation

SW-RC2-PORTFOLIO-01 completed once on 21 December 2026 UTC. The locked Dingdong-Inc FreshRetailNet-50K source passed byte, SHA-256 and contract checks. MA7 passed the forecast gate. Buffer failed the inventory gate. Keep MA7 for comparison only.

## Development results

The RC1 rehearsal scored 5–25 June 2024 after 69 training days, with 1,050,000 pair-days. The gap below is holdout minus rehearsal. Different calendars and history lengths limit interpretation. Status uses separate pre-frozen 69-day and 90-day artifacts.

| Track | Method | Development WAPE | Holdout WAPE | Gap (pp) | Development MAE | MAE change | Development bias | Bias change (pp) |
|---|---|---|---|---|---|---|---|---|
| rolling-observed | MA7 | 35.187% | 35.493% | +0.305 | 0.36843 | +0.03392 | -2.772% | +3.259 |
| rolling-observed | Lag7 | 43.678% | 42.877% | -0.801 | 0.45734 | +0.02872 | -4.927% | +5.576 |
| rolling-observed | Median4 | 40.286% | 40.593% | +0.307 | 0.42181 | +0.03835 | -6.082% | -4.781 |
| rolling-observed | Status | 34.278% | 33.824% | -0.454 | 0.35891 | +0.02452 | -6.673% | +3.335 |
| frozen-observed | MA7 | 37.156% | 36.939% | -0.217 | 0.38905 | +0.02969 | -4.927% | +5.576 |
| frozen-observed | Lag7 | 43.678% | 42.877% | -0.801 | 0.45734 | +0.02872 | -4.927% | +5.576 |
| frozen-observed | Median4 | 40.286% | 40.593% | +0.307 | 0.42181 | +0.03835 | -6.082% | -4.781 |
| frozen-observed | Status | 35.844% | 34.887% | -0.957 | 0.37531 | +0.02018 | -8.046% | +4.293 |

## Final holdout results

26 June to 2 July 2024 inclusive. All 50,000 store–SKU pairs across 898 stores, 865 products and 18 cities were eligible every day. No exclusions. All four methods covered 350,000 rows on each track. Observed sales totaled 396,761.824 normalized units in the 06:00–22:00 window. Rolling forecasts update history daily. Frozen forecasts use only the 25 June close for seven horizons. No tail was lost.

All pooled rolling MA7 tests passed. WAPE 35.493% was below Lag7 at 42.877% and the 40% ceiling. Absolute bias 0.487% was within 5%. Coverage reached 100%. All predictions passed alignment and finite checks. No failed forecast criterion. Status is the LightGBM challenger. Its lower rolling WAPE does not change selection. RMSE was outside the frozen metrics.

Intervals below use the 2.5th and 97.5th percentiles of 2,000 paired store resamples. The rolling MA7 minus Lag7 WAPE gap was −7.385 percentage points [−7.573, −7.191], a 17.22% relative reduction. Bias is signed, with positive values indicating overforecasting. MAE uses normalized sales units.

### rolling-observed · 350,000 rows · 16,160 zero windows

| Method | WAPE [95% CI] | MAE [95% CI] | Bias [95% CI] | Zero MAE |
|---|---|---|---|---|
| MA7 | 35.49% [35.16%, 35.85%] | 0.4023 [0.3981, 0.4065] | 0.49% [0.25%, 0.72%] | 0.7343 |
| Lag7 | 42.88% [42.47%, 43.30%] | 0.4861 [0.4811, 0.4910] | 0.65% [0.30%, 1.00%] | 0.7255 |
| Median4 | 40.59% [40.20%, 41.02%] | 0.4602 [0.4543, 0.4665] | -10.86% [-11.46%, -10.30%] | 0.7513 |
| Status | 33.82% [33.54%, 34.12%] | 0.3834 [0.3789, 0.3882] | -3.34% [-3.69%, -2.98%] | 0.7079 |

### rolling-clear · 206,562 rows · 4,313 zero windows

| Method | WAPE [95% CI] | MAE [95% CI] | Bias [95% CI] | Zero MAE |
|---|---|---|---|---|
| MA7 | 31.90% [31.56%, 32.27%] | 0.3740 [0.3699, 0.3778] | -1.08% [-1.40%, -0.76%] | 0.4460 |
| Lag7 | 39.83% [39.39%, 40.28%] | 0.4669 [0.4620, 0.4719] | -0.25% [-0.70%, 0.21%] | 0.4031 |
| Median4 | 37.27% [36.85%, 37.76%] | 0.4369 [0.4308, 0.4432] | -12.98% [-13.56%, -12.35%] | 0.5459 |
| Status | 30.61% [30.36%, 30.90%] | 0.3588 [0.3542, 0.3636] | -6.18% [-6.58%, -5.78%] | 0.4191 |

### frozen-observed · 350,000 rows · 16,160 zero windows

| Method | WAPE [95% CI] | MAE [95% CI] | Bias [95% CI] | Zero MAE |
|---|---|---|---|---|
| MA7 | 36.94% [36.60%, 37.30%] | 0.4187 [0.4143, 0.4231] | 0.65% [0.30%, 1.00%] | 0.7618 |
| Lag7 | 42.88% [42.47%, 43.30%] | 0.4861 [0.4811, 0.4910] | 0.65% [0.30%, 1.00%] | 0.7255 |
| Median4 | 40.59% [40.20%, 41.02%] | 0.4602 [0.4543, 0.4665] | -10.86% [-11.46%, -10.30%] | 0.7513 |
| Status | 34.89% [34.60%, 35.20%] | 0.3955 [0.3908, 0.4004] | -3.75% [-4.16%, -3.34%] | 0.7411 |

### frozen-clear · 206,562 rows · 4,313 zero windows

| Method | WAPE [95% CI] | MAE [95% CI] | Bias [95% CI] | Zero MAE |
|---|---|---|---|---|
| MA7 | 33.19% [32.83%, 33.57%] | 0.3890 [0.3847, 0.3932] | -0.76% [-1.19%, -0.32%] | 0.4751 |
| Lag7 | 39.83% [39.39%, 40.28%] | 0.4669 [0.4620, 0.4719] | -0.25% [-0.70%, 0.21%] | 0.4031 |
| Median4 | 37.27% [36.85%, 37.76%] | 0.4369 [0.4308, 0.4432] | -12.98% [-13.56%, -12.35%] | 0.5459 |
| Status | 31.61% [31.33%, 31.91%] | 0.3706 [0.3657, 0.3756] | -6.42% [-6.88%, -5.97%] | 0.4372 |

### Flagged windows

143,438 windows had at least one flag. The following descriptive figures subtract clear counts, sales and error totals from observed totals. They carry no additional test or interval. Flags can coexist with sales. Even among fully flagged windows, 1,192 recorded positive window sales. On zero-sales windows WAPE is undefined and MA7 rolling MAE exceeded Lag7's.

| Track | Method | Flagged WAPE | Flagged MAE | Flagged bias | Zero count | Zero MAE |
|---|---|---|---|---|---|---|
| rolling | MA7 | 41.12% | 0.4432 | 2.95% | 11847 | 0.8392 |
| rolling | Lag7 | 47.65% | 0.5136 | 2.05% | 11847 | 0.8429 |
| rolling | Median4 | 45.80% | 0.4937 | -7.55% | 11847 | 0.8261 |
| rolling | Status | 38.86% | 0.4188 | 1.11% | 11847 | 0.8130 |
| frozen | MA7 | 42.82% | 0.4615 | 2.85% | 11847 | 0.8662 |
| frozen | Lag7 | 47.65% | 0.5136 | 2.05% | 11847 | 0.8429 |
| frozen | Median4 | 45.80% | 0.4937 | -7.55% | 11847 | 0.8261 |
| frozen | Status | 40.02% | 0.4314 | 0.43% | 11847 | 0.8517 |

### City results · observed WAPE

| City ID | Rows | Rolling MA7 | Lag7 | Median4 | Status | MA7 bias | Frozen MA7 |
|---|---|---|---|---|---|---|---|
| city-0 | 180677 | 34.88% | 42.29% | 39.91% | 32.85% | 0.68% | 36.33% |
| city-1 | 3157 | 32.61% | 37.81% | 35.29% | 29.48% | -0.52% | 33.15% |
| city-2 | 2849 | 39.56% | 46.19% | 42.49% | 36.19% | -2.37% | 39.88% |
| city-3 | 18536 | 52.78% | 61.94% | 56.23% | 49.29% | 0.76% | 54.26% |
| city-4 | 7987 | 29.57% | 36.45% | 36.31% | 32.16% | -3.58% | 31.67% |
| city-5 | 4739 | 38.20% | 44.89% | 43.31% | 37.38% | -0.20% | 39.64% |
| city-6 | 16688 | 36.91% | 46.34% | 42.04% | 35.44% | 4.22% | 38.48% |
| city-7 | 3108 | 35.63% | 39.36% | 37.19% | 32.23% | -1.18% | 35.29% |
| city-8 | 455 | 34.44% | 40.07% | 40.55% | 32.75% | -4.09% | 35.09% |
| city-9 | 1379 | 42.09% | 52.27% | 48.95% | 38.33% | 1.52% | 46.12% |
| city-10 | 2555 | 31.25% | 39.37% | 39.97% | 32.72% | -2.32% | 32.70% |
| city-11 | 13090 | 28.51% | 36.16% | 34.80% | 30.10% | -1.13% | 30.53% |
| city-12 | 35819 | 40.54% | 48.80% | 45.98% | 38.25% | 1.98% | 42.28% |
| city-13 | 16352 | 34.42% | 38.29% | 35.55% | 30.34% | -0.24% | 34.98% |
| city-14 | 3451 | 37.61% | 45.05% | 40.77% | 35.13% | 0.11% | 38.01% |
| city-15 | 5621 | 40.98% | 50.96% | 46.95% | 40.55% | 7.08% | 41.93% |
| city-16 | 31696 | 32.73% | 39.15% | 38.99% | 31.70% | -1.18% | 34.08% |
| city-17 | 1841 | 28.72% | 36.18% | 36.83% | 30.56% | -4.64% | 29.97% |

## Simulated inventory results

The primary cell used two-day life, one-day lead, shortage weight 2, disposal 1 and overnight holding 0.1. Deltas compare with MA7 inside this cell. The full grid contains 252 policy-cell rows across 54 scenarios. Status covers 27 and Quantile only 9, excluding the primary cell.

| Policy | Cost points | Change | Paired 95% CI for change in points | Fill | Waste | Service |
|---|---|---|---|---|---|---|
| MA7 | 152,675.04 | +0.00% | [0.0, 0.0] | 82.59% | 2.35% | 53.30% |
| Buffer | 81,587.43 | -46.56% | [-74,088.6, -68,097.1] | 95.28% | 5.67% | 83.80% |
| Fixed | 135,560.96 | -11.21% | [-18,147.9, -16,028.0] | 88.49% | 6.75% | 70.22% |
| Lag7 | 156,491.58 | +2.50% | [2,763.4, 4,955.1] | 86.88% | 8.57% | 70.56% |
| Status | 159,186.20 | +4.26% | [4,981.3, 8,131.8] | 81.56% | 2.20% | 49.20% |

Buffer passed the primary negative upper-bound test. It failed dominance in all 54 cells (0 of 54 passed). Dominance requires lower cost, at least equal fill and no higher waste together. The primary increase in waste from 2.35% to 5.67% disqualifies it despite better fill. No robust advantage or ordering recommendation.

## Unverified business assumptions

The simulation treats recorded sales as an exogenous demand path. True unmet demand, economic weights, actual lead times, shelf lives, starting stock and supplier constraints are unknown. No measured savings. One calendar week cannot establish seasonal stability. Store resampling retains dates and cannot capture new calendar shocks.

## Evidence

See [scores](final/scores.csv), [paired intervals](final/bootstrap.json) and [simulation grid](final/grid.csv). Individual predictions and execution records are excluded.
