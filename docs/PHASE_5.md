# Phase 5 · Farm analytics

[Open the worksheet](../sql/05_analytics.sql) · [Plain-English table guide](DATABASE_GUIDE.md#phase-5-reports) · [Test record](TEST_RESULTS.md#phase-5-analytics) · [dbt reference](../analytics/models/analytics.yml)

Choose **one farm and one period type**. `NTR-CYCLE` is the original simulation. `NTR-BAGS-HIDDEN` and `NTR-BAGS-VISIBLE` repeat the same business with different feed evidence. A July sale also appears in its day, week and month. Adding either the histories or the three time scales together would triple the sale.

## Start with three queries

On this Mac open **Poultry Farm DEV → layer_dev** as `farm_reader`. Refresh **Schemas → report → Views**. Open `sql/05_analytics.sql`, select that connection and place the cursor inside one numbered statement. Use **Execute SQL Statement** or **⌘ Enter**. There are ten read-only statements.

1. **Compare June and July 2027.** Run 1. Read across the two rows below. The feed column covers laying feed. Full cost adds service expenses, adjustments and release of the earlier rearing pool. Older eggs are sold at pickup prices and carry the FIFO cost of the day they were produced.
2. **Explain July cash.** Run 2. Start with ₹727,522.79 owed on June 30. Add July sales of ₹3,246,429.62. Subtract ₹92,491.84 cash and ₹3,015,255.58 bank receipts. The buyer owes ₹866,204.99 at close. The ₹138,682.20 gap between sales and receipts is the increase in receivables. Both difference columns should be zero.
3. **Follow July cost back to S2 and S3.** Run 3. The two sheds produced 540,581 commercial eggs at ₹2,767,384.72. Add their costs, then divide by their combined eggs. The repeated `weighted_farm_rate` should equal ₹5.119279. Each row carries only that shed's own costs. Do not average the two rates.

| NTR-CYCLE | June | July |
|---|---:|---:|
| All eggs collected | 448,918 | 555,748 |
| Commercial eggs | 422,859 | 540,581 |
| Sold eggs | 422,859 | 540,568 |
| Laying feed ₹ per commercial egg | 4.413314 | 3.575020 |
| Full ₹ per commercial egg | 6.323803 | 5.119279 |
| Sales | ₹2,558,381.97 | ₹3,246,429.62 |
| Egg gross profit | −₹115,695.19 | ₹479,111.22 |

Sales rose ₹688,047.65 as more eggs were sold despite lower realized prices. July lost 13 stored eggs worth ₹66.32. This loss is recorded separately from gross profit. Higher saleable yield, feed mix and an extra day changed together. [Phase 4 separates price and volume](PHASE_4.md#what-changed-between-two-complete-laying-months). These numbers cannot establish a net profit, a free cash flow or exact realized profit per shed.

### Follow the money

- **4** lists eight W1 invoices still open on July 31. ₹631,614.66 was current and ₹234,590.33 overdue. Change the single cutoff date to review a different close. Future payments are excluded. The repeated total is for checking only.
- **5** follows the July 5 dispatch `W-2027-07-05`. The posted quote of ₹583 per 100 less 10 paise per egg gave ₹5.73. For 7,707 eggs that is ₹44,161.11. Deduct FIFO cost of ₹39,700.65 for ₹4,460.46 egg margin. Review `report.fct_fifo` by the same organization, farm and `source_id`, with `kind='sale'`, for individual laying dates.
- **6** shows all the allocations on the deposit that paid this invoice. Add `applied_inr` by invoice. Count `receipt_inr` once per receipt ID. A partial receipt is valid. An unapplied receipt needs review.
- **9** follows the ₹632,555.64 unpaid at exit on May 1, 2028 through May 14. Amounts due today are current. From the following day the remaining unpaid portion is overdue. **10** lists agreement overlaps and unapplied deposits. Expect no rows on the accepted history.

### Follow the feed

- **7** compares S2 on April 28–30, 2028. In the visible history 43 kg remained overnight. On April 29 zero delivery, a 1,050 kg load and that opening quantity support 1,093 kg of use. Each alternative charges ₹61,738.78 across April 28–29. Hidden use is blank. For the 775 kg manufactured lot and 275 kg purchased lot, run statement 4 in [the earlier worksheet](../sql/04_reconciliation.sql).
- **8** shows two April 30 shed-days affecting one farm date. The provisional ₹58,714.29 is part of the selected cost. Supported kg and grams per bird are unknown. Do not turn a blank into zero. Change the farm to `NTR-BAGS-HIDDEN` to inspect 4,200 unresolved book kg across both equipment accounts. This quantity cannot be assumed physically available.
- For a physical count, filter `report.mart_feed_stock_daily` by store, item and date. Open `count_ids` and look up those IDs in `ops.feed_count`. Conflicting counts keep the book balance and blank out the physical reading until resolved. An agreeing count produces no correction.
- The original 197 kg ready-feed residual remains at ₹6,697.49. Review condition and reserve policy before changing the last order. No disposal, purchase change or profit adjustment was posted.

## How to choose a period

Filter `period_type` to `day`, `week` or `month`. Set `period_start` to the date, Monday or first day of the month. Use India business dates. Keep `iso_year` with `iso_week` across New Year. `period_end` is the calendar boundary, `cutoff_day` the last included date. `covered_days` counts the available days. Farm periods follow the operating cycle, including settlement. Shed periods cover feeding opportunities by stage. The independent acceptance fixtures do not acquire invented cycle days.

Check `is_partial` and `is_complete` separately. A partial week may have evidence for every observed day. A full month may have missing counts. Read `affected_days` alongside `absent_shed_days`, `unpriced_shed_days`, `provisional_shed_days` and `unknown_use_shed_days`. The categories can overlap. A supported-usage rate uses only the matching bird-days or commercial eggs. `selected_inr_per_kg` may include provisional charges. `covered_inr_per_kg` uses priced rows only. Purchased and milled shares are fractions of `identified_kg`. Compare that denominator with selected kg. Mixed equipment outflow has no defensible exact split. Rates use six decimal places after division. Zero output preserves known amounts and leaves the rate blank with a reason.

Use closing quantities, INR and receivables **once at the cutoff**. Add signed movements over disjoint periods instead. Spending on feed purchases and charging production for issues are different events. The released rearing pool already includes prior rearing feed. Avoid counting either cost twice.

## Relationships

Every arrow stays within `org_id` and `farm_id`. Join at the labelled grain before combining amounts.

```mermaid
flowchart LR
    D[dim_farm_date] -->|business day| B[mart_buyer_daily]
    T[dim_buyer_terms] -->|posted agreement_id| I[dispatch and invoice]
    I -->|invoice_id| A[fct_receipt_allocation]
    A -->|receipt_id| R[fct_receipt_balance]
    A -->|buyer and value day| B
    I -->|buyer and pickup day| B
    G[dim_grade] -->|grade| E[egg layers and FIFO]
    E -->|invoice cost| C[mart_cycle_daily]
    I -->|billed sales| C
    F[mart_feed_shed_daily] -->|day, shed, flock| S[mart_shed_period]
    H[fct_shed_cost] --> S
    F -->|daily evidence| P[mart_farm_period]
    C -->|day| P
    D -->|day| P
    D -->|day| S
    K[mart_feed_stock_daily] -->|cutoff| P
```

`ops.farm` and `ops.flock` already provide reusable farm and cohort attributes. `ops.shed` currently has an ID without independently maintained capacities or characteristics. Feed-item transactions carry different grain, prices and labels. No duplicate master data or fictional supplier lots are introduced. Historical terms remain linked even on overlap. Quotes and purchases stay dated transactions.

## Reproduce or recover

```sh
./run db status
./run db check
./run reconcile --saved
.dev/bin/python -m tests.verify_phase5
```

If the server is stopped, use `./run db start`. If the worksheet does not show the views, reconnect, refresh metadata and check the selected database. The commands above inspect saved DEV. Run `./run test`, `./run test --target qa` and `.dev/bin/python -m tests.verify_phase5 --target dev` or `--target qa` for disposable verification. The latter builds twice on the same source records. The regular reconciliation commands also compare each period, shed and buyer date against independently calculated source results. Check `output/reconciliation/saved/<farm_id>/issues.json`, `rules.csv`, `daily.csv` and `invoices.csv` on this Mac.

For repair, first correct the failure in disposable DEV and QA. Then close any open DBeaver transactions, run `./run db build`, check and reconcile again. No migration or data reload is needed. For rollback, keep this checkout and `.local` intact. Use the validated reporting project from `2e3650e` in a separate local copy with the existing DEV configuration and rebuild the prior views. Phase 5-only views can remain unused. Recheck with the Phase 4 reader commands. If source fingerprints differ, preserve the cluster for investigation before any restore. Never reseed to repair a report.

## Files for review

| Area | Paths |
|---|---|
| Report models | `analytics/models/` contains `dim_farm_date.sql`, `dim_buyer_terms.sql`, `fct_receipt_allocation.sql`, `fct_receipt_balance.sql`, `mart_buyer_daily.sql`, `mart_farm_period.sql`, `mart_shed_period.sql`, `mart_feed_stock_daily.sql`, `sources.yml` and `analytics.yml` |
| dbt calculations and checks | `analytics/macros/periods.sql`, `analytics/tests/analytics_periods.sql`, `buyer_daily_conservation.sql` and `buyer_fact_grains.sql` in that test directory |
| Independent audit | `reconciliation/` contains the new `analytics.py` and changes to `analysis.py`, `checks.py`, `close.py`, `eggs.py`, `feed.py`, `operations.py` and `snapshot.py` |
| Tests | `tests/test_ledger.py`, `tests/test_reconciliation.py`, `tests/test_bags.py` and `tests/verify_phase5.py` |
| Operator and project record | `sql/05_analytics.sql`, `README.md`, `PROGRESS.md`, `DECISIONS.md`, `docs/PHASE_5.md`, `docs/DBEAVER.md`, `docs/DATABASE_GUIDE.md`, `docs/BUSINESS_RULES.md` and `docs/TEST_RESULTS.md` |
