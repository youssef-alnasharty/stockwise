# Architecture and data boundaries

The four stages have separate outputs. The web app and Power BI can be used independently.

| Stage | Implementation | Interface and checks |
| --- | --- | --- |
| Historical audit | [Source](../stockwise/source.py), [pipeline](../stockwise/pipeline.py), [SQL](../sql) | Verify training bytes, schema, list lengths, hierarchies and day totals. Compare the generated CSVs, quality report and original reference rendering with [recorded hashes](../evidence/manifest.json). The historical HTML is generated locally from a template. |
| Warehouse | [Loader](../stockwise/warehouse.py), [schema](../sql/08_warehouse.sql) | Build versioned DuckDB relations. Check row counts and date coverage before publishing a snapshot. Use [as-of checks](../tools/verify_warehouse.py) to detect future inputs. |
| Development | [Features](../stockwise/p3.py), [fitting](../stockwise/p3_fit.py), [scores](../stockwise/p3_score.py) | Three weekly origins evaluate rolling and fixed forecasts. [Aggregate selection evidence](../aggregates/selection) retains denominators and the decision. |
| Inventory and evaluation | [Development replay](../stockwise/p4.py), [final forecasts](../RC2-Portfolio/forecast.py), [final simulation](../RC2-Portfolio/simulation.py) | Compare methods over identical keys and inventory scenarios over matched operating assumptions. Aggregate tables are the public audit boundary. |

## Reading the saved results

Use the weekly refits in the [experiment report](phase3/EXPERIMENT_REPORT.md) to understand selection. The application’s Development comparison uses a separate fixed challenger trained through 4 June, with 69 days of history. The final challenger uses 90 days through 25 June. These schedules explain the different Status scores.

[adapter.py](../adapter.py) joins the network and city results to paired intervals, builds the scenario grid and drops one historical Status replay row with unequal opening inventory. The original row remains in the source summary for audit. [Parity checks](../tests/parity.py) cover both periods, the filtered replay and the final grid.

## Presentation

The [frontend](../frontend) bundles a historical snapshot, saved development diagnostics and the adapter outputs. Hash navigation stays in the browser. Theme and user decisions use browser storage. CSV exports are created on the device. No application server or shared journal is required. The [Power BI model](../PowerBI/README.md) imports local training derivatives separately.
