# StockWise 2.1 | Weekly availability review

**Decision memo for inventory planning · 25 June 2024 · FreshRetailNet-50K train**

Review listing status for SKU 751 across stores before any replenishment decision. At City 12, store 636, the monitored count rose from **3 to 112 hours** (+109). There were 22 prior clear days with positive window sales in the preceding 28 days. Normalized sales in the two monitored weeks went from 3.8 to 0. All four sampled stores had 112 flags this week. Check active assortment dates and compare the status feed with receipts. A shared disruption is plausible. Discontinuation, supply and reporting issues cannot be distinguished here.

**Persistent only · City 00 · store 109 · SKU 129.** Hours fell from 107 to 103, so a change rule would pass over this case. All seven days of each week had at least eight flags. Four recent days were fully flagged, below the five-day listing trigger. Sales rose from 0.3 to 2.1 on the normalized window scale. Of 428 stores sampled for the SKU, 12 recorded all 112 hours this week. Check local delivery times, shelf replenishment and status events against the daily trace. Positive sales can coincide with a flag. No causal conclusion or order quantity follows.

## What changes with thresholds?

Uncapped rising counts across 50,000 pairs. Each cell requires four clear days with positive 06–22 sales in 22 May–18 June. Current week 19–25 June, previous week 12–18 June. All comparisons are inclusive.

| Minimum affected days | +8h | +16h | +24h |
|---|---:|---:|---:|
| 2 | 15,067 | 8,736 | 4,620 |
| 3 | 13,533 | **8,271** | 4,525 |
| 5 | 6,705 | 4,694 | 2,923 |

Keep the 3-day, +16h reference. The 350 persistent cases include 39 rising pairs. The union contains 8,582 pairs, including 311 additional persistent cases. Shortlisting only rising pairs gives 173 cases, 41 requiring a listing check. The change rule can miss persistent constraints and pairs without clear sales history. The persistent rule misses shorter disruptions. No labels establish alert accuracy.

The network top ten stayed identical across this grid. Local stability varies. In City 08 the reference has three rising pairs. At five days and +16h it has none, giving zero shared out of three. The Jaccard denominator is the union of the two top sets, each capped at ten within the selected scope. Two empty sets yield a blank rate (N/A) and zero top support. Network ranking starts with all pairs. Rank by additional hours, current hours (both descending), store and SKU (both ascending). No summing city top sets.

## Contract

- Run `python -m stockwise review-v2 --as-of YYYY-MM-DD` for any eligible train date from 1 May to 25 June 2024. Source bytes must match the pinned SHA. Filter to the latest 35 days before any group or peer computation. Require all 50,000 pairs with exactly 35 rows and 35 distinct dates each. The existing offline nine-screen product uses the complete 90-date June snapshot. Earlier CLI reviews contain weekly data only.
- Under `build/v2.1/<date>/`, weekly.csv contains all pairs at one cutoff with both week totals, date anchors, 14 daily flags oldest first, prior support, listing flag, independent rule flags, intersection, union, shortlist membership, sampled SKU denominators and source revision. shortlist.csv is a subset. sensitivity.csv contains one row per scope × affected-day threshold × extra-hour threshold. Scope −1 means network. Threshold rows represent alternatives. Never sum them. Each folder includes a manifest and rejects different outputs on replay.
- Weekly windows use 06:00 inclusive to 22:00 exclusive. Day-level Overview sales use 24 hours. Affected means at least one flagged slot. Persistent means at least eight flagged slots on at least five days in each week. Listing check means at least five recent days with all 16 slots flagged. A human must still check availability, age, terms and receipts.
- The frozen forecast uses one June 25 origin for seven future dates. The rolling comparison uses 21 observed train dates and 1,050,000 pair-days. The one-day simulator is driven by assumptions. None estimates true unmet demand or measured savings.

Adapted from Dingdong-Inc, FreshRetailNet-50K, CC BY 4.0. See [attribution](../NOTICE.md).
