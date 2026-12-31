# The farm database in plain English

**[Browse every table and view in three columns](DATABASE_QUICK_REFERENCE.md)** to find the business question each one answers and what one row means.

Start with **one sale**. A buyer collects eggs, the farm sends a bill, and the buyer pays later. You can follow all three events in DBeaver. You can also find what those eggs cost the farm.

Phase 3.1 adds [six tables and five views for bagged feed](#phase-31-feed-records) to the original 26 tables and 19 views. For every earlier example and row count, **filter to `farm_id = 'NTR-CYCLE'`** in `layer_dev`. The original synthetic cycle uses seed `20271223` and runs January 1, 2027 to May 14, 2028. Comparison histories repeat the same business events. The two short acceptance cases live separately.

Phase 4 adds two views for [shed and stock checks](PHASE_4.md). Phase 5 adds [seven views for reporting](#phase-5-reports). Try the [analytics worksheet](../sql/05_analytics.sql).

## Find your starting point

Double-click **Open Poultry DEV.command**. In DBeaver, expand **Poultry Farm DEV → layer_dev → Schemas**. For `ops.agreement`, choose **ops → Tables → agreement → Data**. For `report.fct_invoice`, choose **report → Views → fct_invoice → Data**. See [connection and restart help](DBEAVER.md).

| I want to know… | Open this first | Read here |
|---|---|---|
| What changed last month? | `report.mart_farm_period` | [Review three queries](PHASE_5.md#start-with-three-queries) |
| Which bills were overdue then? | `report.mart_buyer_daily` | [Follow the money](PHASE_5.md#follow-the-money) |
| How much feed did the birds use? | `report.mart_feed_shed_daily` | [Feeding days](#phase-4-feed-reports) |
| What stock was left on a date? | `report.mart_feed_stock_daily` | [Inventory](#phase-4-feed-reports) |
| How did we decide the price? Did the buyer pay? | `ops.agreement` | [One sale](#one-sale-from-price-to-payment) · [Tables](#sales-and-payments) |
| How do I read rows, keys and measures? | `report.fct_invoice` | [The basics](#how-to-read-the-database) |
| What happened today or across the whole cycle? | `report.mart_cycle_daily` | [Farm reports](#farm-reports) |
| Which farm, sheds, flock and grades are these? | `ops.farm` | [Farm setup](#farm-setup) |
| How many birds moved, died or remained? | `report.fct_bird_daily` | [Birds](#birds) |
| How much feed did we buy, make and use? | `report.fct_feed_ledger` | [Feed](#feed) |
| What did the shed receive, load and use? | `report.fct_feed_daily` | [Bagged feed](#phase-31-feed-records) |
| What did it cost to produce today's eggs? | `report.fct_shed_cost` | [Production cost](#production-cost) |
| How many eggs came in and went out? | `ops.stock_run` | [Egg movements](#egg-movements) |
| What did the eggs sold cost? What is left? | `report.fct_fifo` | [Egg valuation](#egg-valuation) |

Looking at a table already? Search this page for its exact name with **⌘F**. Each entry gives its role, the meaning of one row, the useful fields and how to follow the related records.

## One sale from price to payment

On July 5, 2027, wholesale buyer `W1` picked up **7,707 regular eggs**. Follow invoice `W-2027-07-05`.

**Try it without writing SQL.** Open the **Data** tab for each of these three tables in `ops`. Use the column filters to find the values in bold.

1. In `agreement`, find `source_id` **SIM-TERMS**. The buyer is W1. Look for `discount_paise` of 10 and `credit_days` of 7.
2. In `dispatch`, find `source_id` **W-2027-07-05**. Its `agreement_id` is **SIM-TERMS**. That matching value tells you which terms applied to the pickup.
3. In `invoice`, find `invoice_id` **W-2027-07-05**. The price is 573 paise per egg. The total is 44,16,111 paise. Divide by 100 to get ₹44,161.11.

**To see the records side by side**, open [02_agreement_to_profit.sql](../sql/02_agreement_to_profit.sql) in DBeaver with **File → Open File**. Choose **Poultry Farm DEV**, select one numbered query and use **Execute SQL Statement**. All five queries only read data.

| Query | What to look for | What it means |
|---|---|---|
| 1 | Agreement `SIM-TERMS` | W1 gets 10 paise off each regular egg and 7 calendar days to pay. |
| 2 | Quote, pickup and invoice | ₹583 for 100 eggs ÷ 100 = ₹5.83 each. Subtract ₹0.10 to charge ₹5.73. Multiply by 7,707 to get **₹44,161.11** due July 12. |
| 3 | Production dates | The July 5 sale used eggs laid that day. Their share of production cost was **₹39,700.65**. |
| 4 | Gross profit on the W1 row | ₹44,161.11 − ₹39,700.65 = **₹4,460.46**. |
| 5 | Payment against this invoice | On July 12 the buyer still owed ₹44,161.11. On July 13 the bank payment cleared it. Change the cutoff date in query 5 to compare. |

**The agreement affects what we charge and when we expect payment.** For this pickup the 10-paise discount reduced sales by ₹770.70 compared with charging the full quote. With the same eggs and production costs, gross profit fell by that same amount. To calculate the **cost of eggs sold**, the farm adds feed, other expenses and a share of the cost of raising the birds, then assigns the appropriate share to the eggs in the pickup.

Queries 2 and 4 also show a walk-in sale, `C-2027-07-05`. It has no agreement. It adds ₹2,588.52 to sales and ₹301.37 to gross profit. Together the two sales explain the **₹46,749.63 sales** and **₹4,761.83 egg gross profit** in the daily report. Egg gross profit alone cannot tell you the farm's net profit or bank balance.

## How to read the database

A **table** stores records. A **view** runs a saved calculation or lookup when you open it. In this database, `ops` holds 32 tables and 3 working views. The 30 `report` views reuse those records. Seeing the same sale in both places is normal. Count it once.

| Word | Everyday meaning | Farm example |
|---|---|---|
| Dimension | Describes who, what or where. Use it to label or group records. | `grade` tells you which eggs are regular or large. |
| Fact | Records something that happened or a balance at a point in time. | A dispatch records eggs leaving the farm. |
| Measure | A number you use to answer a question. It can be a stored column or a calculation. | `eggs`, `invoice_inr` and sales minus cost. |
| Grain | What exactly one row stands for. | One invoice can have several rows showing where its eggs came from. |
| Header and lines | The header describes the event. The lines give the details. | One collection in a shed has five grade counts. |
| Bridge | Links two sets of records and can hold a share of an amount. | `allocation` says how much of a payment went to each invoice. |
| Snapshot | A balance at a particular moment. | Eggs remaining at closing time. |
| Staging view | An intermediate calculation used by another report. | `stg_movement` prepares stock movements for costing. |
| Mart | A summary that brings several topics together. | `mart_cycle_daily` gives a whole farm day in one row. |

The labels below describe **how to use** each object. The operational tables serve several purposes. For example, an agreement plays a dimension role because it describes the terms attached to a sale. The reporting model has one explicitly named dimension, `report.dim_grade`. Measures appear inside tables and views.

The first part of a report name is a clue. Read `dim_` as dimension, `fct_` as fact, `stg_` as staging and `mart_` as summary. For example, in `report.fct_invoice`, you can group by `buyer` and `grade`, then add the measures `eggs` and `invoice_inr` to see how many eggs each buyer took and how much you billed.

### How records connect

A **key** identifies a row. A **foreign key** points to a row in another table. A **join** matches records so you can read them together. A report can also calculate a relationship from dates and quantities, as happens when assigning cost to eggs.

**Always match `org_id` and `farm_id` first.** Here they are `ORG-DEMO` and `NTR-CYCLE`. All links below assume both. Then match the extra identifiers shown. `source_id` identifies a record in its own set of events. Two unrelated tables can use the same value.

Read each arrow as “helps determine”.

```text
Quote + buyer terms ──────────────► price per egg
Price per egg × eggs picked up ───► invoice amount
Receipt ──► allocation ───────────► amount paid on that bill

Feed used + expenses + rearing ───► daily production cost
Daily cost + eggs collected ──────► cost by grade and laying date
Oldest eggs used for the pickup ──► cost of eggs sold

Invoice amount − cost sold ───────► egg gross profit
Invoice amount − amount paid ─────► balance owed
```

To follow an invoice by hand, use these matches. The SQL worksheet includes the full joins.

| Start at | Find the same value in | How many can match? |
|---|---|---|
| `agreement.source_id` | `dispatch.agreement_id` | Many pickups can use one agreement. A walk-in can have none. |
| `dispatch.source_id` | `invoice.invoice_id` | One invoice per posted pickup and grade in this model. |
| `invoice.quote_id` | `quote.source_id` | One exact quote revision. Many invoices can use it. |
| `invoice.invoice_id` | `fct_fifo.source_id` with `kind = 'sale'` | One cost row per contributing laying date. |
| `invoice.invoice_id` | `allocation.invoice_id` | Zero or more shares of payments. |
| `receipt.source_id` | `allocation.source_id` | One payment can cover many invoices. |

An agreement with several pickups is **one-to-many**. Payments and invoices are **many-to-many** because a payment can cover several bills and a bill can be paid in parts. The `allocation` table records each pairing.

**Three habits prevent most mistakes.** Read `_paise` as hundredths of a rupee and `_inr` as rupees. Read `day` as the Asia/Kolkata business date and `recorded_at` as the time someone entered the record. Before adding a column, check what one row represents.

- **Add flows** such as eggs collected or sales across days. Use only one level of detail.
- **Take the last balance** for stock, birds or money owed. Adding Monday's and Tuesday's closing balances can count the same eggs twice.
- **Recalculate rates** for a period. Divide total production cost by total eligible eggs. Adding prices or averaging daily unit costs gives misleading results when volumes differ.

## Sales and payments

### `ops.agreement` — What terms did we give the buyer?

**Table · Reference, dimension role · 1 row**

One version of the terms for one buyer and grade. `discount_paise` reduces the quoted price **per egg**. `credit_days` sets how long the buyer may take to pay. `effective_from` is the first valid day. `effective_until` is the first day outside the agreement. A blank end means no end has been entered.

Follow `source_id` to `ops.dispatch.agreement_id`. For W1, `SIM-TERMS` covers regular eggs. The sale appears only when there is a pickup and invoice. The buyer code is stored directly on the agreement and dispatch.

### `ops.quote` — What was the market rate?

**Table · Price observation fact · 360 rows**

One published rate for a market, provider, date, quantity basis and revision. Divide `rate_inr` by `basis_eggs` to get rupees per egg. `per_egg_paise` gives that rate in paise. Rates are useful for comparison, never for adding together.

Follow `ops.invoice.quote_id` to `source_id`. Using just the date could select the wrong revision and change your reconstruction of an old sale.

### `ops.dispatch` — What did the buyer actually take?

**Table · Sale and stock movement fact · 720 rows**

One pickup of one grade by one buyer. `quantity × unit_eggs = eggs` converts trays or individual eggs to one common count. Use `day` and `pickup_at` to check what was available at pickup.

`grade` refers to `ops.grade`. `agreement_id` can point to `ops.agreement`. `source_id` becomes the invoice number. The positive pickup quantity appears as a negative change in `ops.movement`.

### `ops.invoice` — How much did we bill?

**Table · Billing fact · 720 rows**

One bill for a dispatch. `price_paise` is the final price per egg after `discount_paise`. `total_paise` is the amount billed and `due_day` is the deadline. Subtracting the discount a second time understates revenue.

Match `invoice_id` to `ops.dispatch.source_id` for the eggs and buyer. Match `quote_id` to `ops.quote.source_id` for the original rate. Read the saved invoice to see what was actually charged even if rates later change.

### `report.fct_invoice` — Did this sale earn a gross profit?

**View · Invoice fact · 720 rows**

One invoice with quantity, buyer, selling amount and cost together. Calculate `invoice_inr − cost_of_eggs_sold_inr`. `prior_day_eggs` shows how many sold eggs came from earlier days.

This view joins the dispatch and invoice, then adds up the sale's `report.fct_fifo` cost rows by invoice ID. Use it to compare sales without repeating the bill for each production date.

### `ops.receipt` — When did the money arrive?

**Table · Payment fact · 629 rows**

One cash or bank payment. `amount_paise` is the whole payment. `value_day` is the date the money counts as received. A receipt affects cash and the balance owed. The invoice already recorded the sale.

Follow `source_id` through `ops.allocation` to the invoices and their dispatches to find the buyer. The July 13 bank transfer of ₹2,80,831.02 covered three invoices.

### `ops.allocation` — Which part of the payment belongs to this bill?

**Table · Bridge with a payment amount · 812 rows**

One receipt and invoice pair. `source_id` points to `ops.receipt.source_id` and `invoice_id` to `ops.invoice.invoice_id`. A payment can cover multiple bills and a bill can receive multiple payments.

Sum `applied_paise` by invoice. Only ₹44,161.11 of that July 13 transfer belongs to the July 5 invoice. Adding the entire bank amount on each matching row would triple the transfer.

### `report.fct_buyer_close` — How much does a buyer still owe?

**View · Balance snapshot fact · 728 rows**

One buyer on a date with billing or payment activity. `outstanding_inr` carries forward earlier invoices, adds new bills and subtracts allocations on receipt value dates.

This uses `report.fct_invoice`, `ops.dispatch`, `ops.allocation` and `ops.receipt`. For an as-of balance, take the latest row on or before your date for that buyer. W1 owed ₹8,19,403.83 across bills at the July 5 close. Query 5 answers the narrower question about one bill.

## Farm reports

### `report.mart_cycle_daily` — What happened on any day of the cycle?

**View · Daily summary of facts and balances · 500 rows**

One row per farm date from chick arrival through the last egg payment. Start here. Check `phase`, `closing_birds`, `consumed_kg`, `all_eggs`, `sales_inr`, `cash_inr`, `bank_inr` and `receivable_inr`. A day after the hens leave can still show money coming in.

`ops.cycle_day` supplies the dates. The report combines bird, feed, mill, expense, receipt and `report.mart_daily` totals by day. `remaining_pool_inr` tracks rearing cost still to be charged to production. `spent_hen_income_inr` keeps hen sales separate from egg sales.

### `report.mart_daily` — How did egg production and sales perform today?

**View · Summary of production and sales facts · 360 rows**

One farm day during laying. `all_eggs` includes every grade. `commercial_eggs` counts regular and large eggs here. On July 5 the same ₹88,385.06 cost divided by 17,830 collected eggs gives ₹4.957098 per egg. Dividing by 17,158 commercial eggs gives ₹5.151245 per egg.

The view totals `fct_layer`, `fct_stock`, `fct_fifo` losses and `fct_invoice` separately before combining them with `fct_cost_pool` by day. Read `gross_profit_inr` for sales margin and `stock_loss_inr` for shortages. A blank cost per egg can mean zero output. Check `undefined_reason` and `unassigned_cost_inr`.

### `report.mart_period` — How did the whole production period perform?

**View · Summary of facts for the period · 1 row**

One farm across the loaded production period. It totals `report.mart_daily`, includes later payments from `ops.receipt` and checks unreleased rearing cost against `ops.flock`. It has no daily breakdown.

This cycle collected 56,44,088 eggs. Of these, 55,11,559 were commercial. Use `cost_per_commercial_egg_inr_6dp` for the period's ₹5.753180 per commercial egg. The suffix `6dp` means six decimal places.

## Farm setup

### `ops.farm` — Which business and farm own the records?

**Table · Farm dimension · 1 row**

One farm in one organization. The pair `org_id` and `farm_id` connects all farm records. `timezone` sets the local business day and `currency` gives the money unit.

`store_id` identifies the shared egg store. `report.dim_grade` uses that store for each grade. Feed movements use their own store ID.

### `ops.shed` — Which buildings can hold birds?

**Table · Shed dimension · 4 rows**

One shed identified by `shed`. In this example S1 is used for rearing, S2 and S3 house laying birds and S4 stays empty. Those roles come from the cycle's activity. This table lists the shed codes.

Match `shed` in bird lines, feed issues, expense splits and rearing releases. `report.fct_bird_close` starts with the full shed list so vacant sheds remain visible.

### `ops.flock` — Which group of birds are we following?

**Table · Flock dimension with rearing cost settings · 1 row**

One group of birds raised together. `SIM-01` arrived at age 2 days and later occupied two sheds. Follow `flock` through `ops.bird_event`, `ops.feed_move`, `ops.expense_split` and `ops.flock_release`.

`original_paise` is the group's accumulated rearing cost. `already_released_paise` records any portion charged before this reporting window. `release_days` is the planned period for spreading the cost. Count the original amount once for the flock, even when it occupies two sheds.

### `ops.grade` — How do we classify an egg?

**Table · Grade dimension · 5 rows**

One egg category. In this scenario `regular` and `large` are commercial. `small` and `double_yolk` go to gifts and `broken` goes to rejects. `commercial` controls which eggs share the daily production cost. `treatment` explains their intended use.

Match `grade` on collection lines, agreements, pickups, other removals and physical counts. Assigning one egg to two grades would inflate production and distort cost per egg.

### `report.dim_grade` — Where is each grade stored?

**View · Reporting dimension · 5 rows**

One grade with its farm's pooled egg store. This combines `ops.grade` and `ops.farm` using the organization and farm. `report.stg_movement` uses it to attach a store and commercial flag to movements. `report.fct_stock` uses it to show grades even at zero stock.

### `ops.cycle_day` — Where are we in the flock's life?

**Table · Calendar with daily facts · 500 rows**

One date for the farm, linked to `ops.flock` by `flock`. `age_days` and `phase` describe the day. The phases are rearing, laying (`lay`), exit and settlement. `chick_paise` captures chick purchase cost and `spent_hen_paise` records income from selling hens.

`report.mart_cycle_daily` uses `day` to keep all 500 dates. This explains why it has more rows than the 360-day egg report.

## Birds

### `ops.bird_event` — What happened to the flock?

**Table · Event fact header · 600 rows**

One event for a flock. `kind` distinguishes an opening, arrival, death, rearing charge, transfer, correction or exit. `step` gives the sequence. A rearing charge can change cost with no change in birds.

Use `flock` to find the group and `source_id` to find its `ops.bird_line` rows. Count events here. Count birds on the lines. Hen sale income is in `ops.cycle_day`.

### `ops.bird_line` — How did each shed change?

**Table · Event detail fact · 844 rows**

One affected shed for one bird event. Match `source_id` to `ops.bird_event` and `shed` to `ops.shed`. Positive `birds` means birds entered and negative means birds left. `pool_paise` tracks the rearing value moved or added.

On May 6, 2027, one transfer produced three lines. S1 lost 19,596 birds and S2 and S3 received 9,798 each. The farm gained zero birds and incurred no new rearing cost from moving them.

### `ops.bird_position` — How many birds were in that shed after an event?

**View · Running balance fact · 844 rows**

One flock and shed position after a bird line. This combines `bird_event` and `bird_line` by `source_id`, then accumulates changes by `step`. `live_birds` applies from this step up to, but excluding, `until_step`. A blank end marks the last position for that pair.

`placement_paise` follows the value placed with the birds. For how much rearing cost is still waiting to be charged, read `report.mart_cycle_daily.remaining_pool_inr`.

### `ops.bird_count` — Did a physical headcount agree with the records?

**Table · Physical count fact · 0 rows**

One manual check for a flock and shed. Compare `observed` with `book`. `after_event` points to the last `ops.bird_event.source_id` included. An optional `correction_id` points to the event used to fix the count.

An empty table means no manual checks were entered in this simulation. For the number of live birds, use the daily report below.

### `report.fct_bird_daily` — Can I explain the day's change in birds?

**View · Daily movement and balance fact · 850 rows**

One flock, shed and date with a dated event or rearing release. The view combines `ops.bird_event` and `ops.bird_line` and includes dates from `ops.flock_release`.

Check `opening_birds + arrivals + transfers − deaths − sold_hens + corrections = closing_birds`. Transfers and corrections already carry their signs. On May 6, S1 opened with 19,601 birds, lost 5 to mortality and transferred the remaining 19,596.

### `report.fct_bird_close` — Which sheds are occupied at the end?

**View · Latest balance snapshot fact · 4 rows**

One shed, including vacant sheds. The view matches `ops.shed` to the final live `ops.bird_position` by shed. It shows the flock, `closing_birds` and `placement_cost_inr`.

The saved cycle continues past the flock's exit. All four sheds end at zero. Open `report.fct_bird_daily` for an earlier date.

## Feed

### `ops.feed_purchase` — What did we buy and at what price?

**Table · Purchase fact · 86 rows**

One purchased feed or ingredient line. Look at `supplier`, `lot`, `item`, `quantity`, `unit` and `landed_inr_per_kg`. Convert tonnes to kilograms before multiplying by the rate. One tonne is 1,000 kg.

Match `source_id` to `ops.feed_move.purchase_id` for the receipt date, stored kg and value. Buying feed increases stock. Production takes the cost as birds use the feed.

### `ops.mill_batch` — What did the mill produce?

**Table · Manufacturing batch fact · 62 rows**

One run of the mill. `formula_version` identifies the recipe. `output_item` and `output_kg` describe usable feed. `loss_kg` tracks the weight lost. `conversion_paise` adds the cost of processing.

Match `source_id` to `ops.feed_move.batch_id` for all the ingredients taken out and finished feed put back. `report.fct_mill` puts both sides on one row.

### `ops.feed_move` — Why did feed stock change?

**Table · Inventory movement fact · 1,181 rows**

One item on one movement, identified by `source_id` and `item`. Read `kg` and `value_paise` with their signs. A purchase receipt adds stock. Mill inputs take ingredients out, mill output puts finished feed in, and an issue sends feed to birds. A count adjustment records a difference.

Use `purchase_id` for the purchase, `batch_id` for the mill run, or `shed` and `flock` for delivery and use. The original simulation uses `kind = 'issue'` for direct feeding. For bag records read `report.fct_feed_daily`. A transfer changes location, a load moves feed into equipment, and a dispensing record tracks outflow. Charging the purchase, milling inputs and final issue as three expenses would count the same feed multiple times.

### `ops.feed_count` — Did the actual feed weight match the books?

**Table · Physical count fact · 1 row**

One check of an item in a store. On July 6, the records showed 4,875 kg and the physical check found 4,868 kg. The shortage was 7 kg.

Match `correction_id` and `item` to `ops.feed_move.source_id` and `item`. The adjustment records the loss separately from the feed issued to birds.

### `report.fct_feed_ledger` — What was left after each movement?

**View · Movement and balance fact · 1,181 rows**

One `ops.feed_move` row with running totals for its store and item. Sort by `step`. Check `opening_kg + kg = closing_kg`. `closing_inr` is the remaining value and `average_inr_per_kg` is the remaining value per kg.

Filter `is_last = true` to see the ending balance of each item. For an earlier date, take the last step through that day per item and store.

### `report.fct_mill` — Did the mill balance in kg and rupees?

**View · Batch summary fact · 62 rows**

One `ops.mill_batch` with its `ops.feed_move` lines grouped by `batch_id`. Compare `input_kg` with `received_kg + loss_kg`. Divide ingredient cost plus conversion cost by usable output for `mill_output_inr_per_kg`.

On March 12, 2027, the mill used 4,151 kg and lost 83 kg, leaving 4,068 kg of feed. ₹1,07,926.00 of ingredients plus ₹5,811.40 to process them gave ₹1,13,737.40 of finished feed.

## Production cost

### `ops.expense` — What did the farm incur besides feed?

**Table · Expense fact · 1,972 rows**

One actual charge, estimate or later adjustment. Look at `category`, `payee` and `amount_paise`. `service_from` and `service_to` tell you which days benefited. A cost recorded for a service period does not establish when the supplier was paid.

`adjusts` points to the earlier expense's `source_id` when a difference is posted. Follow `source_id` to `ops.expense_split` to find the days and sheds charged.

### `ops.expense_split` — How much of a bill belongs to this shed today?

**Table · Expense allocation fact · 3,412 rows**

One share of a source expense for a day, shed, flock and allocation rule version. Match `source_id` to `ops.expense`. Use `shed` and `flock` to find the recipients. Add the split `amount_paise` values to check the original bill.

On July 5 the ₹2,000 rent charge was divided by live birds. S2 received ₹999.95 and S3 received ₹1,000.05. Adding the original ₹2,000 again would double the rent.

### `ops.flock_release` — How much rearing cost goes into today's eggs?

**Table · Daily cost allocation fact · 720 rows**

One share of a flock's earlier rearing cost for a laying day and shed. `live_birds` helps explain how the amount was shared. `released_paise` is the amount charged to today's production. A release has no new cash payment.

Follow `flock` back to `ops.flock` for the original cost. Follow `day`, `shed` and `flock` to `report.fct_shed_cost`. The two sheds together received ₹17,328.93 on July 5.

### `report.fct_shed_cost` — What did one laying shed cost today?

**View · Daily shed cost fact · 720 rows**

One laying day, shed and flock. The view uses the selected daily charge from `report.fct_feed_daily` and totals expenses from `ops.expense_split` separately, then joins each to `ops.flock_release` by day, shed and flock. This avoids repeating each feed amount for every bill.

`operating_paise` includes feed, original expenses and adjustments. Add `released_paise` for the full production cost. `estimated_paise` identifies the estimated part already included in the original expenses.

### `ops.cost_pool` — What cost did we record when we first closed the day?

**Table · Original daily cost fact · 360 rows**

One saved farm close per production day. `cost_paise` preserves the original production amount and `source_id` tells you which close recorded it.

Find the same `day` in `report.fct_cost_pool` to see whether later expense adjustments changed the cost. Keep the two amounts side by side for comparison.

### `report.fct_cost_pool` — What is the day's cost with all known adjustments?

**View · Current daily cost fact · 360 rows**

One farm production day. It adds `report.fct_shed_cost` across sheds, then brings in the saved close from `ops.cost_pool` by day as `original_paise`. The current `cost_paise` feeds `report.fct_layer` to value eggs.

| July 5 across both sheds | Amount |
|---|---:|
| 2,084 kg of feed consumed | ₹61,456.13 |
| Rent, payroll, power and supplies | ₹9,600.00 |
| Operating subtotal | ₹71,056.13 |
| Share of earlier rearing cost | ₹17,328.93 |
| **Total production cost** | **₹88,385.06** |

## Egg movements

### `ops.collection` — When and where were eggs collected?

**Table · Collection fact header · 1,440 rows**

One collection session in a shed for a flock and date. `slot` is the scheduled time and `collected_at` is the actual time. The example has two sheds and two collection sessions per shed on each of 360 laying days.

Match `source_id` to `ops.collection_line` for egg counts. `shed` and `flock` identify the location and group in the cycle. These two labels on this table are business links without database foreign keys to the shed and flock tables.

### `ops.collection_line` — How many eggs of each grade did we collect?

**Table · Collection detail fact · 7,200 rows**

One grade count for a collection. Match `source_id` to `ops.collection` and `grade` to `ops.grade`. Sum `eggs` to count eggs. The five rows per session include zero counts, so you can distinguish a reported zero from a missing grade.

At the July 5 morning collection, S2 recorded 5,183 regular eggs and S3 recorded 5,093. Together that put 10,276 regular eggs into the shared store.

### `ops.disposition` — Why did eggs leave without a sale?

**Table · Non-sale stock movement fact · 1,081 rows**

One quantity of one grade removed for a reason. `reason` identifies a worker gift, family gift, reject or stock loss. A broken egg appears once in the collection and leaves once as a reject. No invoice is created.

Match `grade` to `ops.grade`. Follow `source_id` and the reason to `ops.movement`, where `kind` carries the reason and the quantity is negative. A physical shortage can link here from `ops.egg_count`.

### `ops.egg_count` — Did the eggs on the shelf match the recorded stock?

**Table · Physical count fact · 1 row**

One physical check of one grade on a day. On July 6, `book` showed 11,131 regular eggs and `observed` showed 11,118. The difference was 13 eggs.

Follow `correction_id` to `ops.disposition.source_id`. Its `stock_loss` movement removed those 13 eggs. The count documents the discrepancy. Deducting it again would record the shortage twice.

### `ops.movement` — What added or removed eggs?

**View · Combined movement fact · 9,001 rows**

One change for a source event and grade. Collections from `ops.collection` and `ops.collection_line` add eggs. `ops.dispatch` and `ops.disposition` remove them. `delta` is the signed change.

Read `kind` before following `source_id` back to the right source. For a collection include `grade` to find the exact line. For a sale use the dispatch ID.

### `ops.stock_run` — Were enough eggs available at pickup time?

**View · Running balance fact · 9,001 rows**

One `ops.movement` row with `on_hand` after that event. It orders movements within each grade by day and event time. At an equal time collections come first. Untimed removals come after the timed events that day.

For regular eggs on July 5, the morning's 10,276 less the 2 pm pickup of 7,707 left 2,569. The evening collection added 6,438. Closing stock was 9,007. A day-end total alone would hide whether the pickup was possible at 2 pm.

### `report.stg_movement` — How does the report prepare the movements for costing?

**View · Staging view for movement facts · 9,001 rows**

One `ops.stock_run` row matched to `report.dim_grade` by grade. It adds `store_id` and `commercial`. `issued_to_date` counts all eggs of this grade taken out of this store so far, including non-sale removals.

`report.fct_layer` uses the collections and `report.fct_fifo` uses the outgoing sequence. For a simple check of available eggs, `ops.stock_run` is easier to read.

## Egg valuation

### `report.fct_layer` — How much did each grade of today's eggs cost?

**View · Production cost fact by grade · 1,800 rows**

One store, grade and laying date. A **layer** here means a group of eggs of the same grade laid that day. It combines collections from `report.stg_movement` with `report.fct_cost_pool` by day. Once pooled, costs follow grade and laying date. You cannot identify a specific sold egg's original shed.

`eggs` counts that grade. `layer_paise` is its share of production cost. Regular and large eggs share the cost in this scenario. Add `layer_paise` across grades. `basis_paise` and `eligible` can repeat the same daily figures on several rows.

### `report.fct_fifo` — Which day's eggs went out and what did they cost?

**View · Cost allocation fact · 1,890 rows**

One part of a removal supplied by one laying date and grade. **FIFO** means **first in, first out**. Use the oldest available eggs of that grade first. The report matches outgoing quantities in `report.stg_movement` to available quantities in `report.fct_layer` within the same store and grade.

`day` is the removal date. `laid_day` is the production date. For a sale, filter `kind = 'sale'` and match `source_id` to the invoice. For a gift, reject or loss, follow the source to `ops.disposition`. `assigned_paise` is the cost of that part.

| Invoice `W-2027-07-06` | Eggs | Cost |
|---|---:|---:|
| Laid July 5 | 9,007 | ₹46,397.26 |
| Laid July 6 | 5,746 | ₹29,313.74 |
| **One July 6 pickup** | **14,753** | **₹75,711.00** |

The buyer pays the pickup price for all 14,753 eggs. The two groups retain their respective production costs. Sum the cost rows before joining them to the bill, or use `report.fct_invoice`. Joining the full invoice to both rows and adding the invoice amounts would double sales.

### `report.fct_stock` — How many eggs remain and what are they worth?

**View · Closing inventory snapshot fact · 1,800 rows**

One date, store and grade. The report starts with the grades in `report.dim_grade`, adds production from `report.fct_layer` and subtracts removals from `report.fct_fifo`. `closing_eggs` gives the remaining quantity and `closing_paise` its cost.

On July 5, the 9,007 regular eggs left in stock carried ₹46,397.26 into July 6. That same amount appears in the first row of the July 6 pickup above.

## Three checks to try in DBeaver

1. **Follow the money for one bill.** Run queries 1–5 in [the agreement worksheet](../sql/02_agreement_to_profit.sql). The July 5 W1 sale earned ₹4,460.46 gross profit, and the bill was paid on July 13. A change to the payment date affects the amount owed at each date.
2. **Account for the July 5 eggs.** Open `report.mart_daily` for `2027-07-05`. This day started with no egg stock value and had no storage loss. The two invoices used ₹41,987.80 of egg cost. The store held ₹46,397.26. Together they explain the full ₹88,385.06 production cost. Use [the eight-query walkthrough](../sql/01_follow_an_egg_sale.sql) to inspect the counts and timing.
3. **Check the whole period.** In `report.mart_period`, compare ₹3,17,08,989.01 of production cost with ₹3,17,08,922.69 of cost sold. The ₹66.32 difference is `stock_loss_inr`. Trace it to the July 6 shortage in `ops.egg_count`, then to `ops.disposition` and `report.fct_fifo`. The reported egg gross profit of ₹15,68,270.28 is sales less cost sold. The shortage is shown separately.

For other days, start with **opening egg value + production cost**. Check that it equals **cost sold + closing egg value + storage loss + unassigned cost**. The [business rules and relationship diagrams](BUSINESS_RULES.md) explain how the farm handles days with no eligible eggs and allocates whole paise.

### Behind the scenes

The reader can open 32 farm tables and 33 views. Two additional tables are for database maintenance. `dev_admin.migration` records each applied database change and its file checksum. `dev_admin.dataset` records the baseline scenario. They help keep the local database reproducible. Neither contributes a business measure.

## Phase 3.1 feed records

For these entries open [the S2 walkthrough](BAGGED_FEED.md). In all joins include `org_id` and `farm_id`. Use the same grade, egg and invoice reports as before. Production cost now uses a single selected feed charge for each shed and flock. Start with the daily view, then follow the event and lot.

### `report.fct_feed_daily` — Which number did we use for eggs?

**View · Daily fact.** One business date, shed and flock. Compare delivered, loaded and used kg. `cost_kg` and `cost_paise` are the selected quantity and amount. Read `basis`, `provisional`, `incomplete` and `problem` before using them. A blank close means unknown. This combines direct issues with the latest bagged revision and feeds `report.fct_shed_cost`.

### `report.fct_feed_lot_day` — Which bags supplied the load?

**View · Lot detail fact.** One daily shed and flock row per contributing bag lot. Match the daily keys above and `lot_code` to `ops.feed_lot`. Check opening, deliveries, transfers, spills and close. In `closing_packs` a positive key is net kg per full bag. Key `0` holds kg of loose feed. No lot split of mixed hopper use is assumed.

### `ops.feed_event` — Who reported the physical operation?

**Table · Event header fact.** One unique submission ID with local time, origin, destination, responsible person and original fields in `payload`. The same ID can safely be retried with identical contents. Match `event_id` to the signed legs in `ops.feed_move`. A transfer has an outgoing and incoming leg for each line.

### `ops.feed_lot` — What does the sticker represent?

**Table · Lot dimension.** One internal code tied to one purchase line or mill run, its original pack groups, loose kg, policy and item. Use `purchase_id` to find `ops.feed_purchase.source_id` or `batch_id` to find `ops.mill_batch.source_id`. A sticker is shared by many bags.

### `ops.feed_recipe` — What did we plan to put in the mill?

**Table · Recipe revision dimension.** One immutable `formula_version` with target quantities by material. Match that version on the finished lot and mill run. Actual ingredients and costs come from `mill_input` rows in `ops.feed_move` by `batch_id`. Adding targets to actuals would overstate inputs.

### `ops.feed_origin` — Which lots could have contributed?

**Table · Many-to-many bridge.** One possible originating lot per movement. Match `source_id` and `item` to `ops.feed_move` and `lot_code` to `ops.feed_lot`. A mixed outflow can have several candidates. The bridge records no measured percentage. Never repeat a movement amount for every candidate.

### `ops.issue_evidence` — What did an older issue mean?

**Table · Evidence lookup.** One classification per known direct movement, matched by `source_id` and `item`. A simulated direct issue has an explicit basis. An unclassified historical issue retains its cost and receives a review flag. We have no measured biological intake for it.

### `ops.feed_revision` — Did a later observation change the number?

**Table · Audit fact.** One version per farm, date, shed and flock. `facts` and `lots` retain the daily calculation and breakdown. Compare revisions by `revision` and inspect `reviewer`, `reason` and `recorded_at`. Earlier charges and their replacements are alternatives. Use the latest once.

### `report.stg_feed_revision` — Which calculation is current?

**View · Staging.** One latest revision per shed, date and flock with the first amount retained as `first_paise`. The daily and lot views unpack this same revision. The difference from the first charge explains a later change in egg cost.

### `report.fct_feed_carry` — What quantity and value remain in each location?

**View · Movement and running balance fact.** One signed bagged ledger leg with its effective `event_at`. `stock_kg` and `stock_paise` accumulate by store, item and `cost_key`. For a traced lot the key is its code. For a valued pool it is `@average`. Filter `is_last` for ending book balances. Equipment balances can include quantities awaiting a physical check.

### `report.mart_feed_period` — What did a kilogram cost across days?

**View · Period summary.** One shed and flock over the loaded history. Compare expected feeding days with observed days. An absent day has no report. An unpriced day has evidence without a usable amount or quantity. Provisional days can have a cost and still lack supported use. These counts can overlap. In a full cycle, `period_inr_per_kg` is blank if coverage is incomplete, provisional or unexpected. `covered_inr_per_kg` uses just matched priced rows. Earlier standalone examples without a calendar keep their observed rate. Check `confirmed_inr_per_kg` for a rate free of provisional charges.

## Phase 4 feed reports

### `report.mart_feed_shed_daily` — What happened to feed in this shed today?

**View · Daily fact.** One organization, farm, date, shed and flock. Start with bird positions and the calendar for rearing, or `ops.flock_release` for laying. A missing feed report still gets a row. An unexpected report gets a warning. Check `expected`, `observed`, `basis` and `review_reason` first.

Think of April 29 in S2 in the visible simulation. The truck delivered zero. Staff loaded 1,050 kg from bags already there. The equipment started with 43 kg and ended empty, supporting 1,093 kg of use. The selected charge was ₹32,254.42. Grams per live bird and kg per dozen are calculated measures. A blank means the evidence or a denominator is missing. Feed ₹ per commercial egg covers only laying feed. Use `report.mart_daily` for full production cost.

Match the five keys and `revision` to `report.fct_feed_lot_day` to inspect `lot_codes`. Each lot has its own row. Adding the shed cost once per lot would count it twice on a two-lot load. Collection grades are already summed for the shed.

### `report.mart_feed_stock_daily` — What was left at closing time?

**View · Daily inventory snapshot.** One organization, farm, date, store, item and valuation group. Opening plus signed change equals closing in both kg and INR. Follow `report.fct_feed_ledger` for movements and `report.fct_feed_carry` for bagged value. A traced group identifies a lot. `@average` keeps a pool intact and `@legacy` identifies the original item account.

Filter to one closing day. A balance of 197 kg yesterday and 197 kg today is still 197 kg. Check `last_movement_day`, `observation_day` and `observed_variance_kg`. A count taken before an adjustment preserves the original discrepancy. `unresolved_book_kg` marks equipment whose book balance lacks a matching observation. Check it physically before treating it as usable stock.

Phase 5 also shows `count_ids` and `observation_conflict`. Two staff members who count the same 100 kg do not create another 100 kg. If readings disagree, confirm them using the IDs before accepting a physical balance.

## Phase 5 reports

Keep `org_id` and `farm_id` together in every join. Choose one farm at a time. When selecting a period, choose only one of `day`, `week` and `month`. [Relationship diagram](PHASE_5.md#relationships)

### `report.dim_farm_date` — Which dates belong to this week or month?

**View · Date dimension.** One local day per farm, including gaps between events. Use `day` for the date you mean, such as pickup or payment. Week starts Monday. A bill can be due in the future. A calendar row alone does not prove the farm reported that day. Check `is_cycle_day`, `partial_week` and `partial_month`.

### `report.dim_buyer_terms` — Which deal applied to this pickup?

**View · Agreement dimension.** One version per agreement ID from `ops.agreement`. Join `ops.dispatch.agreement_id` to see the buyer, grade, discount in paise and credit days. The first date is included and the end date excluded. `has_overlap` warns about competing versions. A later rate leaves the price on the original invoice intact.

### `report.fct_receipt_allocation` — Which bill did this payment cover?

**View · Allocation fact.** One receipt ID and one invoice ID. The same receipt may appear on three rows if it paid three bills. Sum `applied_inr` to find the value applied to each invoice. `pickup_day` tells you when eggs left, `due_day` when payment was due and `value_day` when the money counts.

### `report.fct_receipt_balance` — Has the whole deposit been explained?

**View · Receipt fact.** One receipt ID, linked to `ops.receipt.source_id`. The deposit less all applications leaves `unapplied_inr`. A nonzero result needs checking. Count the full amount once here, even when multiple allocation rows carry the same ID.

### `report.mart_buyer_daily` — How much did a buyer owe on a particular evening?

**View · Daily balance and flow fact.** One buyer per day from first activity to the farm cutoff. Opening plus sales less cash and bank allocations gives closing debt. Current plus overdue amounts equal this close. July 31 has eight open wholesale invoices. Choose a single day to total outstanding money. Use statement 4 to see the invoices as they stood then.

### `report.mart_farm_period` — How did a day, week or month perform?

**View · Farm period fact.** One period type and start date per farm. Use `period_end` for the calendar end and `cutoff_day` for the last actual date. Sales, receipts, costs and quantities moved are flows. Closing birds, stock and debt are balances. Add flows between disjoint periods and use one closing snapshot. `is_partial` concerns dates. `is_complete` also checks evidence. A partial result can still contain real sales.

### `report.mart_shed_period` — Why did the cost of one egg change?

**View · Shed period fact.** One period, shed, flock and stage. Keep rearing separate from laying. Link to `report.mart_feed_shed_daily` and `report.fct_shed_cost` by shed, flock and covered dates. Divide summed cost by matching egg output to calculate a combined rate. An unsupported feeding day leaves consumption unknown. Sold eggs came from the pooled store, so a shed cannot claim the actual profit on an invoice.
