# MA7 model card

**Decision** Keep MA7 as the selected comparison rule. The one-time holdout passed all four pooled rolling thresholds. See FINAL_EVALUATION.md for the challenger results and failed simulation criterion.

**Target and population** Normalized observed sales from 06:00 inclusive to 22:00 exclusive for 50,000 known store–SKU combinations in Dingdong-Inc FreshRetailNet-50K (CC BY 4.0). History runs from 28 March through 25 June 2024. Test dates run from 26 June through 2 July. All zero and flagged windows count.

**Computation** Arithmetic mean of the last seven completed windows. No fitted weights. Recompute after close for rolling forecasts, repeat one level over seven horizons for frozen forecasts. Release predictions before inserting each day's outcomes. No future covariates, recovery adjustment or prediction interval.

**Comparators** Lag7, median of four corresponding weekdays, and a frozen LightGBM L1 Status model with 48 trees, 22 features and 6.1 million train examples. The [90-day metadata](../RC2-Portfolio/status90.json) identifies the frozen artifact. The weights are excluded. See the [evaluation protocol](../RC2-Portfolio/PROTOCOL.md) for feature definitions and thresholds.

**Scope** Use for retrospective portfolio analysis. No evidence for new pairs, automatic replenishment or financial impact. Status achieved the best rolling WAPE, while MA7 had lower absolute pooled bias. Selection remained fixed. No post-test training.
