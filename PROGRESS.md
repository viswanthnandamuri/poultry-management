# Resume here

## Future enhancement recorded · 2026-12-29

[Batch barcodes](docs/BATCH_BARCODES.md) and [ADR 013](DECISIONS.md) capture the owner's preference for reusable lot and permanent shed codes, unique movement IDs and a shared manual and scan posting path. A disposable DEV check with `.dev/bin/python` verified two raw lots, two manufactured batches, a retry, a second trip and rejection of excess stock. [Results](docs/TEST_RESULTS.md#batch-identifier-compatibility). No schema, application or saved data changes. Scanning, printing, hardware and serialization remain deferred. Resume the Phase 3.1 manual review below.

## Phase 3.1 verified locally · 2026-12-29

**Stop at manual review. Phase 4 has not started.** [Feed guide](docs/BAGGED_FEED.md) · [Two validation queries](sql/03_bagged_feed.sql) · [Evidence](docs/TEST_RESULTS.md#phase-31-bagged-feed) · [Decisions](DECISIONS.md).

The `layer_dev` upgrade is installed and backed up locally. Select one farm at a time. `NTR-CYCLE` is the original 500-day baseline. `NTR-BAGS-HIDDEN` and `NTR-BAGS-VISIBLE` repeat the same birds and sales. Only the last three laying days switch to bag evidence. Measured hopper carryover moves ₹2,547.30 from April 28 to April 29. April 30 remains provisional and use is unknown.

- `./run example`, `./run test` and `./run test --target qa` passed. Both suites passed 54 Python tests and 12 dbt checks. Baseline DEV and QA ZIPs matched the pre-change archive. Both `./run cycle --bagged` targets, `./run db bags`, the original and new reader checks and the isolated restore drill passed.
- **Next phone task** — run `./run db start` if needed, then `.dev/bin/python -m tests.verify_bags`. Review S2's 43 kg equipment carryover, missing April 30 close and the three-lot mill trace. Confirm the real hopper and line boundary, recoverable residuals, bag weights and pooling policy before changing costing assumptions. Await owner direction.
- Owner update supersedes older layout notes. Four layer sheds total 40,000 birds. Individual capacity and the number of separate rearing sheds are open. The paired scenario uses one example rearing location and four layer locations.

## Prior milestones

**2026-12-23 · Phase 3 complete locally.** Independent Case A and Case B match all 62 supplied expectations. The seeded cycle reconciles 500 days across DEV and QA. [Test evidence](docs/TEST_RESULTS.md) · [Cycle guide](docs/CYCLE.md) · [Decisions](DECISIONS.md) · [Business rules](docs/BUSINESS_RULES.md)

## Manual review · 2026-12-27

The [plain-English database guide](docs/DATABASE_GUIDE.md) covers every farm table and view. Checked all 45 names, types and row counts against `layer_dev` and ran all five [agreement and profit queries](sql/02_agreement_to_profit.sql) as `farm_reader`. The July 5 W1 invoice earned ₹4,460.46 gross profit and cleared on July 13. No schema, data or pipeline changes.

Next, run `./run db start` if needed, then follow the [three-table exercise](docs/DATABASE_GUIDE.md#one-sale-from-price-to-payment) in DBeaver. Review the synthetic buyer discount and credit days with the owner before using them as real terms. Phase 4 remains pending.

## Before Phase 4 · 2026-12-23

The owner is reviewing the data manually in DBeaver. Use the persistent PostgreSQL DEV database `layer_dev` for future development on this Mac. The original 500-day cycle remains under `NTR-CYCLE`. [DBeaver guide](docs/DBEAVER.md) · [Manual validation SQL](sql/01_follow_an_egg_sale.sql)

- `./run db start` starts the saved server. `./run db check` checks read access and totals. The Mac launcher opens the saved connection and worksheet.
- After testing new migrations and models on disposable databases, `./run db build` applies them to this DEV copy. Keep existing data and applied migration files intact. Default example/test/cycle commands remain isolated.
- The saved reader session, restart, repeated setup and all eight worksheet queries were verified. The 500 rows × 40 fields matched the exported CSV. No blocker remains for manual review.

## From a phone

> Read AGENTS.md and PROGRESS.md. When the owner requests Phase 4, use persistent DEV and start with an independent report-to-ledger reconciliation for the default cycle. Show price, volume, feed, grade and payment timing effects. Keep UI and hosting deferred until the numbers and exceptions are reviewed.

Use this checkout. Run `./run cycle` to recreate `output/cycle-20271223.zip` and the CSVs. The first file to inspect is `daily.csv`. Local outputs are reproducible and ignored by Git. A fresh checkout needs [setup](README.md). The persistent server is local and synthetic. No production deployment, public service, frontend or paid infrastructure was added.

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
