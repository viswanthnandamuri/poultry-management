# poultry-management

Layer farm in NTR district, Andhra Pradesh. Milestone 1 reconstructs synthetic egg collections, pooled stock, pickup invoices and settlement for July 1–8, 2027. Daily costs are temporary test inputs. The example is a management reconciliation only.

**Resuming from a phone?** Start at [PROGRESS.md](PROGRESS.md). See the [operating rules and diagram](docs/BUSINESS_RULES.md), [decisions](DECISIONS.md) and [verified numbers](docs/TEST_RESULTS.md).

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

## How a run works

1. [Local runner](farm/local.py) starts an empty private PostgreSQL cluster with TCP disabled, creates `layer_dev` or `layer_qa` and applies [SQL migrations](migrations). The cluster administrator is separate from the tenant login.
2. [Case B adapter](farm/load.py) reads fixture metadata and Case B inputs from [the synthetic dataset](Layer_Farm_Test_Cases.json) plus [temporary costs](fixtures/interim_costs.json). It validates and posts one transaction. Only [the tests](tests/test_ledger.py) use expected results.
3. [dbt](analytics/models) builds views and checks [stock, costs, prices and allocations](analytics/tests). The example prints the daily close, invoice detail, balances and totals. Tests compare the same views with the fixture and run negative scenarios.
4. The database stops and its temporary files are removed. Code, source fixtures, decisions and test evidence persist in Git. A rerun rebuilds everything. Generated dbt files and local environments are ignored.

PROD is reserved for a later, explicitly approved rollout on an independent host. The runner accepts only DEV and QA. Never direct fixture loads to a live business database.
