# Resume here

**2026-12-21 · Milestone 1 complete locally.** The original repository held a one-line README and the two supplied files. There was no implementation. The [master brief](Poultry_Farm_Initialization.md) and [synthetic dataset](Layer_Farm_Test_Cases.json) are preserved.

## Next session

> Resume from AGENTS.md and PROGRESS.md. Start milestone 2 with independent Case A. Reconcile chick intake, mortality and the S1 to S2/S3 transfer in birds and accumulated cost. Then derive Case B's daily costs without using expected fields. Keep the first milestone green.

1. In this checkout run `./run test` for the baseline or `./run example` for the numbers. A fresh checkout needs the [README setup](README.md). Each run creates and removes its own local database.
2. Add a new migration and tests for flock movement and placement. Test one flock, a single age group per occupied shed, zero movement revenue and balanced destination costs. Keep the supplied aggregate deaths undated within the rearing phase.
3. Separately use Case B's explicit opening. Implement weighted-average receipts, mill mass and value, shed feed issues, shared costs and capped rearing release. Replace `fixtures/interim_costs.json`. Verify the nine feed fields, remaining flock pool, daily amounts, zero-output handling, corrections and late bills.
4. Rerun the DEV and QA suites. Record new evidence and unresolved decisions. Full-cycle seeded generation follows these reconciliations.

## Last verified state

- [First migration](migrations/001_egg_ledger.sql), [Python loader](farm/load.py), [dbt views](analytics/models) and [acceptance tests](tests/test_ledger.py) cover Case B's egg flows, pricing, invoicing and payments.
- DEV and QA each passed 22 integration tests and 5 dbt checks. All 40 applicable fixture values matched. Gross profit was ₹24,404 using temporary costs. Buyer balance reached zero July 8. [Detailed evidence](docs/TEST_RESULTS.md)
- [Business rules and ERD](docs/BUSINESS_RULES.md) · [Decisions and open questions](DECISIONS.md). No owner answer blocks the next synthetic step.
- No frontend, paid resources, public services, external data upload or production deployment. Resume remotely through a session attached to this workspace. A separate remote clone will need authorized synchronization first.
