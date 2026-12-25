# Inventory simulation assumptions

The [final grid](../aggregates/final/grid.csv) uses the same observed 16-hour sales path for every policy. Demand does not respond to simulated stock. Start empty, warm up with MA7 for 14 days and carry remaining lots and outstanding orders into scoring.

1. After close, project usable stock at arrival, taking intervening demand and expiry into account. MA7 tops up to one daily level and Buffer to 1.5 levels.
2. Receive fresh lots before demand on the arrival day. Serve earliest expiry first, lose unmet demand, expire final-day stock and carry the rest.
3. Reconcile demand, stock and pipeline balances. Charge shortage points for unmet volume, disposal points for expiry and 0.1 point per unit of overnight stock.

| Parameter | Tested values |
| --- | --- |
| Shelf life in days | 1, 2, 3 |
| Lead time in days | 1, 2 |
| Shortage weight | 1, 2, 5 |
| Disposal weight | 0.5, 1, 2 |

MA7, Buffer, Fixed and Lag7 each cover 54 cells. Status covers 27 with one-day lead. Quantile covers nine with one-day life and lead. Compare within matched cells only.

Fill is fulfilled volume divided by observed volume. Waste is expired quantity divided by opening stock plus receipts. Service is the share of pair-days without unmet demand. A policy dominates MA7 only with lower cost, no lower fill and no higher waste.

The primary cell uses two-day life, one-day lead, shortage weight 2 and disposal weight 1. Buffer passed the negative upper confidence bound for cost there, but failed the separate requirement of joint dominance in every cell. See the [final comparison](../aggregates/FINAL_EVALUATION.md). Real supplier constraints, stock age and monetary costs are unknown.
