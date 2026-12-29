# Full-cycle synthetic dataset

For the Phase 3.1 comparison use `./run cycle --bagged`. [The bagged feed guide](BAGGED_FEED.md) describes the two alternative workflows, hidden readings and provisional charges. This page describes the unchanged Phase 3 fixture.

Run `./run cycle` from the prepared checkout. Start with `output/cycle-20271223/daily.csv`. The ZIP in `output/` contains the same CSVs, source events and parameters. The cycle uses a fresh local database and does not read either acceptance case. All values are invented. Use this history to test reconciliation and exception handling.

## Scenario

[Edit the parameters](../fixtures/cycle.json) or pass `--seed 42` for another deterministic sequence. The seed drives integer draws for daily mortality, feed variation, collection mix, production, prices, partial pickups and settlement timing. Age curves use linear interpolation between the configured knots. A rate of 10,000 basis points represents 100%. Feed curves are synthetic consumption data only.

The default places 20,000 chicks in S1 on January 1, 2027. The 126th rearing day ends with a transfer of 19,596 survivors. The model splits the same flock between S2 and S3. S4 remains vacant. Laying runs for 360 days starting May 7, 2027. On May 1, 2028, the 18,900 remaining birds leave. The last egg payment arrives May 14. A single run represents one flock. To test another rotation, change `start`, `flock`, `rearing_shed`, `layer_weights` and the age and timing parameters together. Overlapping cycles are outside this scenario.

Feed starts as purchased complete feed, passes through a blend and becomes entirely farm-milled. The model purchases about seven days of cover when remaining stock cannot meet that day's issue. Prices change twice. Mill batches use one synthetic aggregate input, a measured output and a loss. The input is a costing placeholder with no recipe. Expenses exclude mill conversion costs already absorbed in the feed.

## Reading the export

| Files | Grain and use |
|---|---|
| `scenario.json`, `events.jsonl` | Effective parameters and one dated source record per day. Use these to trace draws, changes in prices and pickup timing. |
| `daily.csv` | One row per calendar day. Sum flows such as sales and deaths. Take the latest row for balances such as feed, eggs, unreleased cost and receivables. |
| `birds.csv` | Shed and flock movements per active day, including both transfer lines. |
| `feed.csv`, `mill.csv` | Signed item movements with before/after mass and value, plus mill batch reconciliation. A negative issue leaves stock. |
| `expenses.csv`, `costs.csv` | Expense allocations and daily production cost components by flock and shed. Charges during rearing enter the pre-lay pool. |
| `collections.csv`, `eggs.csv` | Observed shed and session counts by grade, then daily pooled grade movements and closing stock. |
| `fifo.csv`, `invoices.csv` | Outgoing quantities by contributing production date, then invoice terms and assigned cost. Stock losses have a separate event kind. |
| `payments.csv` | One allocation per receipt and invoice. Group by receipt to reconstruct the bank transfer. |

Dates are local to Asia/Kolkata. Money columns ending in `_paise` are in hundredths of a rupee. Columns ending in `_inr` are rupees. Keep rates at source precision until posting. The ZIP excludes runtime clocks and logins so identical runs can be compared. Deliberately invalid scenarios are isolated in [test code](../tests/test_cycle.py).

## Worked trace from the default seed

On July 5, 2027, the morning sessions produced 5,183 and 5,093 regular eggs. At 14:00 the buyer collected 7,707 of the 10,276 available. The quote of ₹583 per 100 less 10 paise per egg fixed invoice `W-2027-07-05` at ₹44,161.11. The closing calculation included both sessions and assigned ₹39,700.65 of FIFO cost to that sale. The price stayed ₹5.73 per egg. A live implementation would post the invoice and reserve available quantity at pickup, then finalize assigned cost at close. This simulator processes whole days in a batch.

On July 6, 9,007 regular eggs carried forward, 16,877 arrived and 14,753 left for sale. The physical count found 11,118 against a book quantity of 11,131. A separate 13-egg loss removed ₹66.32 from stock. A 7 kg feed shortage removed ₹206.43. Neither adjustment created sales or changed the observed production counts.

## Management interpretation

The simulated wholesale discount affects 52,33,971 eggs. At unchanged volume, one extra paise of deduction reduces revenue by ₹52,339.71. Review the price basis and payment terms together. The buyer's balance peaked at ₹12,18,903.56 on October 30, 2027.

The purchasing rule also left 197 kg of ready feed valued at ₹6,697.49 after the June 9 switch to exclusively milled issues. Its book value carries to exit. Flag the lot for review and model a documented return, loss or other disposition before using the inventory value for planning. The model has no shelf-life evidence. Another 10,378 kg of milled feed remained at exit. Neither stock balance is a cash receipt.

Gross profit covers egg sales less assigned cost of eggs sold. Storage and feed losses are shown separately. Spent-hen income is separate and has no payment record here. No supplier or operating cash-out schedule is modeled. The result cannot establish net profit, liquidity needs or a live budget.
