# Phase 4 · Follow feed, eggs and money

**Review one history at a time.** `ORG-DEMO / NTR-CYCLE` is the original synthetic farm. The other two farm IDs replay the same flock and sales with bagged feed for the final three laying days. Add neither comparison to the original. Only the difference between hidden and visible equipment isolates measurement timing. The direct cycle also changes the purchasing and feed assumptions.

[Open the eight DBeaver queries](../sql/04_reconciliation.sql) · [Evidence](TEST_RESULTS.md#phase-4-reconciliation) · [Table guide](DATABASE_GUIDE.md) · [Owner decisions](../DECISIONS.md)

## First five minutes in DBeaver

1. On the Mac run `./run db start` if stopped, then `./run db check`. Reconnect **Poultry Farm DEV** as `farm_reader`. Refresh **layer_dev → Schemas → report → Views**. Open the SQL file, choose this connection and run one statement at a time with **⌘ Enter** or **Execute SQL Statement**.
2. Start at **2**. Follow S2 down the three visible days. On April 28, 2028 it received 2,100 kg, loaded 1,050 kg and carried 43 kg in equipment. Supported disappearance was 1,007 kg. April 29 had **no delivery**, a 1,050 kg load and 1,093 kg of supported use costing ₹32,254.42. Hidden use is blank. Both charge ₹61,738.78 over the two days. On April 30 only the delivery is known. The ₹29,357.14 charge is provisional. A blank is unknown.
3. Run **3** and compare the same date across the two farms. Then **4** shows the S2 775 kg manufactured lot and 275 kg purchased lot. Expand `receipt_draws` for the three mill inputs. They total 5,500 kg and ₹143,000. Deduct 110 kg process loss, add ₹7,700 conversion once and value the 5,390 kg output at ₹150,700. A bag trace ends at loading when the equipment mixes lots.
4. Run **5** at the final date. Look for `ready` and `@equipment:S2`. Change the cutoff to `2028-04-28` to see the visible 43 kg and ₹1,259.01. On the final date each hidden equipment account has 2,100 unresolved **book** kg. Physical stock there is unknown. The latest count can predate the balance. The July 6, 2027 feed variance is the difference before the recorded correction. Sum changes across time, take balances once.
5. **6** lists eight shed-days for review. **8** separates absent, unpriced, provisional and unknown-use coverage. **1** defaults to April 2028. Change the three values for farm, focus date and `'day'`, `'week'` or `'month'`. Weeks start Monday in Asia/Kolkata. Check the date count because a boundary week can be partial. **7** shows the ₹632,555.64 still owed at exit on May 1 clearing by May 14. The ₹2,362,500 spent-hen income is separate from egg sales and receipts.

### Read cost per egg correctly

| Local date | Hidden feed | Visible feed | Hidden full ₹/egg | Visible full ₹/egg |
|---|---:|---:|---:|---:|
| April 28 | ₹61,486.73 | ₹58,939.43 | 6.350787 | 6.167818 |
| April 29 | ₹61,990.82 | ₹64,538.12 | 6.273440 | 6.453156 |
| April 30 | ₹58,714.29 | ₹58,714.29 | 6.093001 | 6.093001 |

Across both sheds ₹2,547.30 moves one day later with the hopper reading. Both alternatives still have a provisional ₹58,714.29 on April 30. Its inclusion raises that day's production cost to ₹85,643.22. Omitting it would remove the whole laying-feed component without evidence that the birds went unfed. Keep it flagged pending a count. The direct cycle costs ₹3,806.35 less over the full production period. That difference cannot establish a saving from owning a hopper or changing measurement.

Divide the **selected laying feed charge** by the same rows' commercial eggs to see the feed component. Full cost adds service expenses, true-ups and rearing release. Rearing feed is already inside the released pool. Avoid adding it twice. Egg gross profit uses FIFO cost of eggs actually sold. Inventory shortages, spent hens and buyer collections have separate lines. The ₹66.32 loss on 13 eggs explains the original difference between production cost and cost sold. The simulated 7 kg feed shortage is a separate stock correction.

Query 1 counts shed-days. Divide sums over matching priced rows. The confirmed-only rate drops provisional rows from both amounts and kg. The complete rate is blank when coverage is incomplete or provisional. Grams per bird use supported kg and the corresponding live bird-days. The dozen calculation uses matching supported kg and commercial eggs. Zero denominators yield blanks. The direct share describes the issue method. Purchased and milled shares divide by identified kg only. These two classifications overlap. Visible mixed equipment use and a delivery proxy have no defensible origin split. Check `identified_kg` against `covered_kg` before comparing mixes.

## What changed between two complete laying months?

The first two adjacent full months in the original history have direct issues throughout. June has 30 days and July has 31. The sales increase is mostly more eggs. Neither buyer paid a higher average rate.

| Buyer and grade | June eggs × average ₹ | July eggs × average ₹ | Volume effect | Price effect | Sales change |
|---|---:|---:|---:|---:|---:|
| W1 regular | 413,907 × 6.048130 | 525,398 × 6.002950 | +₹674,312.10 | −₹23,737.80 | +₹650,574.30 |
| Walk-in large | 8,952 × 6.145944 | 15,170 × 6.097023 | +₹38,215.48 | −₹742.13 | +₹37,473.35 |
| Total | ₹2,558,381.97 | ₹3,246,429.62 | +₹712,527.58 | −₹24,479.93 | **+₹688,047.65** |

Within buyer and grade use the change in eggs times the prior realized rate, then the change in rate times current eggs. The check uses exact fractions from invoice totals. Display rates use six decimals. Round each volume contribution to paise, leaving the rounding remainder in price. New groups contribute current sales and absent groups subtract prior sales separately. Both were zero here.

| Metric | June 2027 | July 2027 |
|---|---:|---:|
| Collected / commercial | 448,918 / 422,859 | 555,748 / 540,581 |
| Commercial yield / large share of commercial | 94.20% / 2.12% | 97.27% / 2.81% |
| Commercial eggs per live bird-day | 0.7223 | 0.8962 |
| Feed kg, purchased + milled | 8,984 + 52,932 | 0 + 65,534 |
| Selected laying feed / effective ₹ per kg | ₹1,866,209.40 / 30.1410 | ₹1,932,588.03 / 29.4899 |
| Feed / full cost per commercial egg | ₹4.413314 / ₹6.323803 | ₹3.575020 / ₹5.119279 |
| Prior-day eggs sold / prior FIFO cost | 25,130 / ₹162,122.12 | 45,516 / ₹232,770.93 |
| Egg gross profit | −₹115,695.19 | ₹479,111.22 |
| Cash + bank receipts | ₹2,188,036.31 | ₹3,107,747.42 |
| Receivables, opening → closing | ₹357,177.13 → ₹727,522.79 | ₹727,522.79 → ₹866,204.99 |

Feed quantity rose 3,618 kg and spend rose ₹66,378.63 despite a lower blended rate. More eggs per bird-day spread that spend across more saleable eggs. The flock's stage, month length and feed mix changed together. This comparison alone cannot attribute the improvement to milling. Older eggs earn the pickup-day invoice price while retaining the production day's FIFO cost. The pickup therefore determines when their margin is recognized. July lost 13 regular eggs to the recorded shortage. It sold 540,568 commercial eggs.

June sales exceeded receipts by ₹370,345.66. July's gap narrowed to ₹138,682.20. Receipts increased ₹919,711.11, which equals the sales increase plus ₹231,663.46 from the change in collection timing. Rising unpaid balances still tie up cash.

### ADR 008 · Smaller last order

The June 3 order was 6,944 kg at ₹34/kg, ₹236,096. A separate calculation buys 6,747 kg for ₹229,398. It holds delivery dates, unit rate, preceding stock and all subsequent issue kg fixed, recalculates moving-average withdrawals through June 9 and checks stock never goes negative. Assume the supplier allows that exact size without a freight or price change and that no safety stock is required.

Purchase value falls ₹6,698. Closing stock falls 197 kg and ₹6,697.49 to zero. The remaining **₹0.51 decrease in issued cost** reflects blending and paise rounding. This estimates the issue-cost effect only. It posts no profit, disposal, expiry or supplier payment. A smaller order reduces the buffer against a late delivery or unexpected demand. Confirm order increments, freight, usable condition, alternate use and reserve policy before acting.

## Reproduce and diagnose

```sh
./run reconcile --target dev
./run reconcile --target qa
./run reconcile --target qa --seed 42
./run reconcile --saved
.dev/bin/python -m tests.verify_phase4
```

The first three build private PostgreSQL histories with the project loader and dbt. The fourth reads existing DEV using `farm_reader` in one repeatable-read, read-only snapshot. It expects all three full histories and takes no seed. The last checks original-seed results and executes the worksheet as the reader. For an isolated full acceptance run use `.dev/bin/python -m tests.verify_phase4 --target dev` or `--target qa`. The original `./run cycle` archive is unchanged.

Open `output/reconciliation/<target>-<seed>/<farm_id>/` or `output/reconciliation/saved/<farm_id>/`. These ignored local outputs are regenerated per run. Use `summary.json` for totals, `rules.csv` for checks, passes, errors and reviews, `issues.json` for source keys and next checks, `daily.csv` for movements and value bridges and `invoices.csv` for pickup cost, allocations and final payment dates. The direct history also has `comparison.json`. A numeric difference is actual minus expected. Decimal JSON strings preserve exact units. Blank CSV cells indicate unknown or inapplicable values.

The audit rebuilds dated placements, stock and withdrawals, latest evidence, expense shares, production pools, physical pickup availability, FIFO queues, original quote terms and invoice balances from `ops`. Only then does it compare the corresponding report rows. An empty history, omitted mandatory rule, duplicate key, unsupported missing charge or mismatch fails the command. Review-only rules can be absent. Bag-specific checks apply to bag histories. Delivery or load proxies, outstanding equipment book quantities, the two synthetic count shortages and ready-feed residual require review even on a successful run. Test-only expectations live in `tests`. The audit targets these single-cohort synthetic cycles. It cannot independently verify real consumption, the spent-hen price or a physical count beyond the supplied observations.

## Recovery on this Mac

Keep `.local` and the current checkout intact. If disconnected, run `./run db status`, start if needed and reconnect. If the reports need repair, close open DBeaver transactions, fix the isolated failure first, then run `./run db build`, `./run db check` and `./run reconcile --saved`. No new migration or data reload is required. If one comparison is missing, preserve the partial history and investigate. Avoid seeding or restoring over the saved data. For a rollback of reporting logic use the prior validated dbt models from `098af5d` in a separate local copy, test there, then rebuild only those reporting views against the existing DEV configuration. Verify the original reader checks again. The two extra views are additive and can remain unused. For suspected source damage preserve the cluster and validate a backup in a separate instance before considering a restore.

## Changed paths for review

| Area | Files |
|---|---|
| Run and output | `farm/__main__.py`, `.gitignore` |
| Independent checks | `reconciliation/__init__.py`, `snapshot.py`, `checks.py`, `operations.py`, `feed.py`, `eggs.py`, `close.py`, `analysis.py` and `runner.py` in the same package |
| PostgreSQL views in dbt | `analytics/models/mart_feed_shed_daily.sql`, `mart_feed_stock_daily.sql`, `mart_feed_period.sql`, `mart_cycle_daily.sql` and `sources.yml` in the same folder |
| Verification | `analytics/tests/daily_conservation.sql`, `tests/test_reconciliation.py`, `tests/test_bags.py`, `tests/test_ledger.py` and `tests/verify_phase4.py` |
| Operator worksheet | `sql/04_reconciliation.sql` |
| Project records | `README.md`, `PROGRESS.md`, `DECISIONS.md`, `docs/PHASE_4.md`, `docs/DATABASE_GUIDE.md`, `docs/DBEAVER.md`, `docs/BUSINESS_RULES.md` and `docs/TEST_RESULTS.md` |
