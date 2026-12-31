# poultry-management

Layer farm in NTR district, Andhra Pradesh. Run two independent acceptance examples or a full synthetic cycle from chick arrival through final egg payment. Daily costs come from feed movements, expenses and rearing release. These are management reconciliations for development.

**Resuming from a phone?** Start at [PROGRESS.md](PROGRESS.md). See the [operating rules and diagram](docs/BUSINESS_RULES.md), [decisions](DECISIONS.md) and [verified numbers](docs/TEST_RESULTS.md).

## Phase 5 · Farm analytics

Start with [the first three DBeaver queries](docs/PHASE_5.md#start-with-three-queries) and [the worksheet](sql/05_analytics.sql). Select one farm and one period type. Review the [model contracts](analytics/models/analytics.yml) and [test evidence](docs/TEST_RESULTS.md#phase-5-analytics).

```sh
./run reconcile --saved
.dev/bin/python -m tests.verify_phase5
```

Both commands use the local reader. The existing reconciliation now checks every farm and shed period, agreement, receipt, calendar and buyer-day against source calculations. To reproduce two builds on one disposable database, use `.dev/bin/python -m tests.verify_phase5 --target dev` or `--target qa`. For the second seed, run `./run reconcile --seed 42 --target qa` followed by `.dev/bin/python -m tests.verify_phase5 --check-seed-42`.

## Phase 4 · Reconciliation

Start with the [worked comparison and recovery guide](docs/PHASE_4.md), [eight read-only DBeaver queries](sql/04_reconciliation.sql) and [test evidence](docs/TEST_RESULTS.md#phase-4-reconciliation). Each run audits the original history first, then each bagged alternative separately.

```sh
./run reconcile --target dev
./run reconcile --target qa
./run reconcile --target qa --seed 42
./run reconcile --saved
.dev/bin/python -m tests.verify_phase4
```

The first three commands build disposable databases. The last two need the existing saved histories and reporting views on this Mac. The reader path has no load or rebuild step. Outputs live under ignored `output/reconciliation/`, separate from the portable Phase 3 ZIP. An audit error exits nonzero. Review flags identify uncertainties such as delivery-only costs.

## Phase 3.1 · Bagged feed

The [future barcode workflow](docs/BATCH_BARCODES.md) describes reusable lot and shed identifiers, partial withdrawals and the rules that manual entry and scanning will share.

Read [the feed walkthrough and recovery steps](docs/BAGGED_FEED.md). The [DBeaver worksheet](sql/03_bagged_feed.sql) checks S2 over two days and traces the egg cost to three ingredient lots. Select one `farm_id` at a time. `NTR-CYCLE` remains the original history. `NTR-BAGS-HIDDEN` and `NTR-BAGS-VISIBLE` are alternative simulations of the same farm.

```sh
./run cycle --bagged --seed 20271223
./run db bags
.dev/bin/python -m tests.verify_bags
```

The first command runs a disposable comparison. The second upgrades the saved synthetic DEV database and adds the comparison histories if absent. The third verifies the worksheet as the reader. On a fresh checkout complete `./run db setup` before using `./run db bags`.

## Browse the persistent DEV database

Find a table or view in the [three-column quick reference](docs/DATABASE_QUICK_REFERENCE.md). Each name links to the full explanation.

Start with the [farm database in plain English](docs/DATABASE_GUIDE.md). It explains every table and view, what each row represents and how to follow a buyer's terms through to profit and payment. Try the [five read-only queries](sql/02_agreement_to_profit.sql) alongside it.

On the prepared Mac, double-click **Open Poultry DEV.command** in Finder. In DBeaver, open **Poultry Farm DEV → layer_dev → Schemas → report → Views → mart_cycle_daily → Data**. See [connection and restart instructions](docs/DBEAVER.md) and the [eight-query walkthrough](sql/01_follow_an_egg_sale.sql).

The default cycle is already loaded in a persistent, loopback-only local server. Run `./run db start` after a reboot, `./run db check` to verify the data and `./run db build` for future migrations and dbt changes. On a fresh checkout, use the setup below and run `./run db setup` once. The simulation and test commands below continue to use separate temporary servers and leave DBeaver's records untouched.

## Generate a complete synthetic cycle

```sh
./run cycle
```

The default [scenario](fixtures/cycle.json) creates 500 business dates. Open `output/cycle-20271223/daily.csv` or use the complete `output/cycle-20271223.zip`. See the [cycle guide](docs/CYCLE.md) for individual ledgers, assumptions and a worked intraday pickup. Each run replaces the generated files for that seed and environment. The inputs and generator are versioned. Local exports are ignored by Git.

```sh
./run cycle --seed 42
./run cycle --target qa
.dev/bin/python tests/verify_export.py
```

Use the same seed in both environments for comparison. The verifier defaults to the configured seed and accepts an optional integer seed argument. It checks the two ZIP files byte for byte and independently recomputes daily balances from the exported CSVs.

## Run locally

From the repository root on the prepared Mac, run the example and tests separately.

```sh
./run example
./run test
```

For a clean QA pass with separate credentials use `./run test --target qa`. A failed check returns a nonzero exit code. The test command uses its own disposable PostgreSQL database, including a same-database replay test. No persistent server, Docker, external credentials or network access is required after installation.

### Fresh checkout

Tested on Apple silicon, Python 3.12.16, PostgreSQL 16.2 via the local pgserver wheel, dbt Core 1.12.0 and dbt-postgres 1.10.2. Run as a regular user with permission to create a private Unix socket in `/tmp`. Environments that prohibit local sockets need permission to run the two commands on the host.

```sh
python3.12 -m venv .dev
.dev/bin/python -m pip install --only-binary=:all: -r requirements-dev.txt
./run test
```

If only system Python 3 is available, the equivalent project-local bootstrap used on this Mac is below. Package and Python downloads need network access.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install uv==0.14.0
export UV_CACHE_DIR="$PWD/.local/cache" UV_PYTHON_INSTALL_DIR="$PWD/.local/python" UV_PYTHON_BIN_DIR="$PWD/.local/bin"
.venv/bin/uv venv .dev --python 3.12
.venv/bin/uv pip install --python .dev/bin/python --only-binary :all: -r requirements-dev.txt
./run test
```

## How a disposable example, test or cycle run works

1. [Local runner](farm/local.py) starts an empty private PostgreSQL cluster with TCP disabled, creates `layer_dev` or `layer_qa` and applies [SQL migrations](migrations). The cluster administrator is separate from the tenant login.
2. [Acceptance loader](farm/load.py) reads the metadata and separate Case A and B inputs in [the synthetic dataset](Layer_Farm_Test_Cases.json). Only [the tests](tests/test_ledger.py) use expected results. The cycle command uses its [own generator](farm/cycle.py) and [posting adapter](farm/cycle_load.py). Each history posts atomically.
3. [dbt](analytics/models) builds views and checks [stock, costs, prices and allocations](analytics/tests). The example prints the daily close, invoice detail, balances and totals. Tests compare the same views with the fixture and run negative scenarios.
4. The database stops and its temporary files are removed. Code, source fixtures, decisions and test evidence persist in Git. A rerun rebuilds everything. Generated dbt files and local environments are ignored.

PROD is reserved for a later, explicitly approved rollout on an independent host. The runner accepts only DEV and QA. Never direct fixture loads to a live business database.
