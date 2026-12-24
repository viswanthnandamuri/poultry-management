# Resume here

**2026-12-23 · Phase 3 complete locally.** Independent Case A and Case B match all 62 supplied expectations. The seeded cycle reconciles 500 days across DEV and QA. [Test evidence](docs/TEST_RESULTS.md) · [Cycle guide](docs/CYCLE.md) · [Decisions](DECISIONS.md) · [Business rules](docs/BUSINESS_RULES.md)

## From a phone

> Read AGENTS.md and PROGRESS.md. Start phase 4 with an independent report-to-ledger reconciliation for the default cycle. Show price, volume, feed, grade and payment timing effects. Keep UI and hosting deferred until the numbers and exceptions are reviewed.

Use this checkout. Run `./run cycle` to recreate `output/cycle-20271223.zip` and the CSVs. The first file to inspect is `daily.csv`. Local outputs are reproducible and ignored by Git. A fresh checkout needs [setup](README.md). No live database, uploads, public services, frontend or paid infrastructure were added.

## Verified commands

- `./run example` reconstructs the two supplied cases using calculated costs.
- `./run test` and `./run test --target qa` each passed 35 Python tests and 11 dbt checks.
- `./run cycle` and `./run cycle --target qa` each passed 11 dbt checks on a full independent cycle.
- `.dev/bin/python tests/verify_export.py` compared the two ZIPs byte for byte and checked 500 dates, 720 invoices and five grades from the portable files.

## Open business issues

The synthetic buyer owed ₹6,32,555.64 at flock exit, cleared 13 days later. The feed purchasing rule leaves 197 kg of ready feed after the blend transition. Investigate earlier purchase cutoffs and residual stock handling before relying on inventory or margin forecasts. Owner confirmation remains open for shed limits, overlapping grades, price terms, tray size, rearing release policy, reporting week and operating cash flows.

## History

- 2026-12-21 · Milestone 1 initialized the PostgreSQL, Python and dbt pipeline for pooled eggs, FIFO costing, invoices and settlement. The two supplied source files were preserved.
- 2026-12-23 · Milestone 2 completed the interrupted integration, replaced temporary costs, checked movements, feed, mill, allocation, corrections and release.
- 2026-12-23 · Phase 3 added the [generator](farm/cycle.py), [posting adapter](farm/cycle_load.py), [scenario](fixtures/cycle.json), complete daily close and portable exports. The default seed is 20271223. The generated numbers are synthetic.
