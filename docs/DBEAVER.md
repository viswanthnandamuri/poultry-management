# Inspect the farm in DBeaver

Use the [table and view quick reference](DATABASE_QUICK_REFERENCE.md) to choose a report or look up what one row means. The sections follow the folders under **Schemas**.

The saved connection **Poultry Farm DEV** opens `layer_dev` on this Mac. The original cycle `NTR-CYCLE` uses seed 20271223. The 500 days run from January 1, 2027 through May 14, 2028. **Filter to a single farm ID.** The two new comparison histories repeat the same birds and sales. The two short acceptance cases remain isolated.

## Review Phase 5

Open [05_analytics.sql](../sql/05_analytics.sql) in the saved connection and refresh **report → Views**. Use **Execute SQL Statement** inside each numbered query. Read [the walkthrough and diagram](PHASE_5.md) for the expected rows.

1. Compare June and July in `mart_farm_period`. Read one history and time scale at a time.
2. Reconcile July sales, receipts and the increase in unpaid invoices. Check both differences equal zero.
3. Follow July cost to `mart_shed_period`. The combined rate should equal ₹5.119279 per commercial egg.

Statements 4–6 follow unpaid invoices, terms, FIFO cost and receipt allocations. Statements 7–10 show the April feed boundary, buyer settlements and exceptions. If a query takes several seconds, let it finish. Run the [saved reader checks and recovery steps](PHASE_5.md#reproduce-or-recover) from this checkout.

## Review Phase 4

Use the existing connection. Refresh **report → Views** after the build. Open [04_reconciliation.sql](../sql/04_reconciliation.sql), choose **Poultry Farm DEV** in the editor and execute one statement at a time. [The five-minute guide](PHASE_4.md#first-five-minutes-in-dbeaver) explains the expected rows.

- **2 → 3 → 4** follows S2's overnight feed into cost per egg, the mill and purchase receipts.
- **5 → 6 → 8** shows stock at a cutoff, exceptions and missing or provisional coverage. A blank use field means unknown. Keep hidden equipment out of any verified physical total.
- **1** lets you choose the farm, date and day, Monday week or calendar month. **7** follows egg payments after flock exit.

From the project folder use `./run reconcile --saved`, then `.dev/bin/python -m tests.verify_phase4`. Both use the restricted reader. For this saved database no reseeding or comparison load is needed. See [recovery](PHASE_4.md#recovery-on-this-mac) if the reports are unavailable.

## Review bagged feed

Open [03_bagged_feed.sql](../sql/03_bagged_feed.sql) and run each statement separately. In **report → Views → fct_feed_daily → Data** choose `NTR-BAGS-HIDDEN` or `NTR-BAGS-VISIBLE`, S2 and April 28–30, 2028. Compare `delivered_kg`, `loaded_kg`, `used_kg` and `basis`. See [the worked example](BAGGED_FEED.md).

## First look

New to tables and relationships? The [farm database guide](DATABASE_GUIDE.md) explains the tables and views in plain English. Follow [one sale using just the Data tabs](DATABASE_GUIDE.md#one-sale-from-price-to-payment) or open [02_agreement_to_profit.sql](../sql/02_agreement_to_profit.sql) to see the matching records together.

1. Double-click **Open Poultry DEV.command** in the project folder in Finder. It starts PostgreSQL if needed and asks DBeaver to open [01_follow_an_egg_sale.sql](../sql/01_follow_an_egg_sale.sql). If already connected, you can go straight to step 2.
2. Expand **Poultry Farm DEV → Databases → layer_dev → Schemas** in Database Navigator. Some navigator layouts put **Schemas** directly under the connection.
3. Open **report → Views → mart_cycle_daily → Data**. Sort by `day`. Each row summarizes one business date. DBeaver can display the first batch of rows before fetching more. Use the first worksheet query to jump directly to July 4–6.
4. In the SQL editor, check that the active connection is **Poultry Farm DEV**. If the worksheet is missing, use **File → Open File** and choose `sql/01_follow_an_egg_sale.sql`. Select a single query and use **Execute SQL Statement**. Each query is read-only.
5. Expand **ops → Tables** to inspect the individual source records. Keep `org_id` and `farm_id` in joins. Amounts ending in `_paise` are hundredths of a rupee. Amounts ending in `_inr` are rupees. Times are local to Asia/Kolkata.

## Follow one sale

The worksheet has eight queries. Start with the three daily rows. Then move from source counts through the sale and its settlement.

| Query | Where to look | Check for the default cycle |
|---|---|---|
| 1 | `report.mart_cycle_daily` | July 5 ended with 9,007 regular eggs. Total egg sales across grades were ₹46,749.63. |
| 2 | `ops.collection` and `ops.collection_line` | S2 and S3 reported 5,183 and 5,093 regular eggs at 11 am. Their 10,276 combined count is available before the pickup. The running slot total repeats across sheds. |
| 3 | `ops.stock_run` | The 2 pm pickup removed 7,707, leaving 2,569. Evening collection added 6,438. The day closed with 9,007. |
| 4 | `ops.dispatch`, `ops.quote` and `ops.invoice` | `W-2027-07-05` charged ₹583 per 100 less ₹0.10 per egg. 7,707 × ₹5.73 = ₹44,161.11. |
| 5 | `report.fct_shed_cost` | Sum the two sheds once. Feed ₹61,456.13 + other costs ₹9,600 + rearing release ₹17,328.93 = ₹88,385.06 for the day. |
| 6 | `report.fct_fifo` | July 6's wholesale dispatch used 9,007 eggs from July 5 and 5,746 from July 6. Cost follows the original day. Price follows pickup. |
| 7 | `ops.egg_count` | The July 6 book count was 11,131. A physical count of 11,118 recorded a 13-egg shortage. |
| 8 | `ops.receipt` and `ops.allocation` | The July 13 bank payment covered three invoices. ₹44,161.11 settled the July 5 invoice. Add allocation amounts only. The bank total repeats across rows. |

For bird movement, start at `report.fct_bird_daily` and look at May 6, 2027. For feed, follow `report.fct_feed_ledger` by item and step. Sum flows such as production or sales over dates. Use the final row for balances such as birds, inventory and receivables.

## Connection details and recovery

| Field | Setting on this Mac |
|---|---|
| Connection | Poultry Farm DEV |
| Driver | PostgreSQL |
| Host | `127.0.0.1` |
| Port | `55432` |
| Database | `layer_dev` |
| Authentication | PostgreSQL PgPass |
| Username | `farm_reader` |
| Access | Read-only, synthetic demo organization |

A private `~/.pgpass` entry matches the exact host, port, database and reader login. Use the IP above. Do not share the file. If you need to recreate the connection, choose **Database → New Database Connection → PostgreSQL**, enter these values, choose **Test Connection**, download the PostgreSQL JDBC driver if prompted, and save as **Poultry Farm DEV**. The existing profile is already configured.

On a fresh Mac, complete the [Python setup](../README.md#fresh-checkout) and run `./run db setup`. This creates new local credentials. For a new DBeaver profile without the matching PgPass entry, use username/password authentication and run `./run db copy-password` to place the new reader password on the Mac clipboard. Paste it only into the password field, then clear the clipboard. The database setup command does not modify any home-directory PgPass file.

## Running PostgreSQL

From Terminal, change to the checkout once per session.

```sh
cd "$HOME/Poultry Management"
./run db status
```

| Command | Effect |
|---|---|
| `./run db start` | Start the existing server after a reboot or stop. Reconnect in DBeaver. |
| `./run db check` | Check the reader permissions and print the date range, eggs, sales and unpaid balance. |
| `./run db stop` | Stop only this local server, disconnect clients and retain data. Close work first. |
| `./run db setup` | First installation. Repeating it preserves the loaded history and rebuilds views. |
| `./run db build` | Apply pending migrations and rebuild/test the dbt views against existing DEV records. Use for later development. |
| `./run db bags` | Upgrade and add the two comparison histories if absent. Keep the original cycle. |
| `.dev/bin/python -m tests.verify_bags` | Run the two feed queries and compare the three histories. |
| `.dev/bin/python -m tests.verify_devdb` | Run the worksheet and compare every daily value to the default Phase 3 CSV. Requires the corresponding `./run cycle` export. |

Closing DBeaver leaves PostgreSQL running. No login service was installed. After a Mac restart use the Finder launcher or `./run db start`. If a connection is refused, check status before changing DBeaver settings. If port 55432 is occupied, leave any unrelated server alone. Inspect the private project log at `.local/postgres-dev/postgres.log`.

## Boundary for future phases

This database is the persistent local DEV working copy. The project uses PostgreSQL from its Python environment, with data in `.local/postgres-dev/data`. Keep this folder and the surrounding private configuration in place. Git excludes the files. Do not copy passwords into SQL, Git or messages. No other device can connect directly. A phone session attached to this Mac can work through the local checkout. A remote clone needs its own setup.

The local reader uses loopback TCP with SCRAM. Loader and migration roles use a private Unix socket. Migration digests in `dev_admin.migration` protect applied history. Add a new numbered migration instead of modifying an applied file. The original seed parameters are in `dev_admin.dataset`. The setup command refuses to replace them with a different scenario. Keep experimental reseeding and destructive tests in the disposable runner. Test migrations in isolation before updating DEV. Local persistence provides no off-host backup or production deployment.

See the official [DBeaver PostgreSQL connection guide](https://dbeaver.com/docs/dbeaver/Database-driver-PostgreSQL/) for the connection dialog and the [DBeaver command-line reference](https://dbeaver.com/docs/dbeaver/Command-Line/) for the launcher. The PostgreSQL [client authentication reference](https://www.postgresql.org/docs/16/auth-pg-hba-conf.html) describes the local connection rules.
