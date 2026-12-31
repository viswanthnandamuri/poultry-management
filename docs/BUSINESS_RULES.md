# Operating model and reconciliation

Read [the Phase 3.1 update](#phase-31--feed-evidence-and-revised-owner-context--2026-12-29) for the confirmed layer shed layout and current handling of deliveries, loads and consumption. Earlier examples below describe the original direct-issue histories.

## Owner context

One layer business in NTR district, Andhra Pradesh, starts with zero birds, no inherited transactions and no opening debt. About 20,000 chicks is a plan. Record arrivals from source events. Four sheds and 40,000 stated capacity await a usable layout. Chicks arrive around two days old and move from rearing to layer accommodation. Each occupied shed holds one age group. One flock can span multiple sheds.

Feed moves from purchased complete feed through a blend to farm-milled feed. Track consumption per shed and stock for feed, ingredients and medicines. The farm counts eggs twice daily by shed and pools them physically. A regular wholesale buyer can collect some or all available eggs. Local customers often buy large eggs. Workers and family may receive small eggs. Keep other income from manure, empty bags and spent hens separate. Owner and supervisor enter data initially. Later worker access should be limited, with English and Telugu support.

The [decision log](../DECISIONS.md) separates the synthetic choices from those facts. The egg example uses Case B. The transfer case and [full cycle](CYCLE.md) have separate opening positions.

## Implemented grains

Each operational key includes organization and farm. Rows carry recording time and the synthetic login as actor. Event time and business date are distinct. All business dates use Asia/Kolkata. One farm has one pooled egg store and one feed store.

```mermaid
erDiagram
    FARM ||--o{ COLLECTION : records
    COLLECTION ||--|{ COLLECTION_LINE : counts
    GRADE ||--o{ COLLECTION_LINE : classifies
    COLLECTION_LINE }o--|| LAYER : pools
    COST_POOL ||--|{ LAYER : values
    LAYER ||--o{ FIFO_ISSUE : supplies
    DISPOSITION o|--|{ FIFO_ISSUE : removes
    DISPATCH o|--|{ FIFO_ISSUE : sells
    AGREEMENT o|--o{ DISPATCH : covers
    DISPATCH ||--|| INVOICE : bills
    QUOTE ||--o{ INVOICE : prices
    INVOICE ||--o{ ALLOCATION : clears
    RECEIPT ||--|{ ALLOCATION : funds
```

Layer and FIFO issue are derived. Each issue belongs to exactly one dispatch or disposition. A prior day's stock can supply a later dispatch.

| Record | Grain and control |
|---|---|
| Collection and lines | One source per day, shed, flock and scheduled slot, plus actual timestamp. One count per physical grade, including zero. Missing counts block close. |
| Disposition | One source, grade, quantity and reason. Gifts and rejects leave the pool once. |
| Cost pool and layer | One original close per production day plus any later allocated differences. One pooled layer per store, grade and production day. Use allocated layer value when summing across grades. |
| Quote and agreement | Provider, market, effective day, original basis and revision for quotes. One agreement version per ID with buyer, grade and effective interval, excluding its end date. |
| Dispatch and invoice | One source ID per pickup and grade in this case. Keep original unit, conversion, single eggs, buyer and pickup time if supplied. Invoice retains the quote revision link, deduction, agreed unit price, amount and due day. |
| FIFO issue | One outgoing event × grade × contributing layer. Quantity and cost are allocated together. |
| Receipt and allocation | One cash or bank receipt on value day. One allocation per receipt and invoice. A transfer can settle several invoices from the same buyer. |
| Reports | One stock snapshot per store, grade and production day. One buyer balance per activity day. Daily farm totals and one bounded period with later settlements. Never sum snapshots over dates. |

## Close and formulas

1. **Count each egg once.** Collected = sum of all mutually exclusive grade counts. Eligible = regular + large here. Per grade, closing = opening + collections − dispatches − gifts − rejects. Check the running quantity after every event, including between collections. Unspecified pickup times have only the fixture's relative order. The adapter requires a whole day's complete input.
2. **Set the price at pickup.** Convert the original INR quote to paise per egg by multiplying by 100 and dividing by its basis in eggs. Subtract the agreed paise and round half up to a whole paise per egg. Multiply by dispatched eggs. Due day = pickup day + credit calendar days. Missing quote or ineffective agreement blocks posting. A revision after posting leaves the invoice intact.
3. **Assign production cost.** The two unit costs are total production cost divided by all eggs and by eligible eggs respectively. For any period divide summed costs by summed quantities. Round displayed ratios to six decimals. Return null with a reason for a zero denominator. If no eggs qualify, disclose unassigned production cost separately and retain the original close. This handling awaits owner review.
4. **Value eggs still held.** Regular and large share one daily cost per eligible egg. Gifts and rejects carry no second charge. Number eligible eggs in deterministic grade order. Each interval receives the difference between the rounded cumulative costs at its two endpoints. This allocates whole paise without losing a rounding remainder. FIFO matches cumulative receipts to issues in the same grade. Reconcile opening egg value + production cost = assigned cost of sales + closing egg value + storage loss + unassigned cost.
5. **Separate profit and payment.** Gross profit = posted net egg sales − cost of eggs sold. No returns or credit notes occur in this case. Outstanding per invoice = posted amount − allocations through value day. Allocations must equal the receipt and cannot overpay the invoice or predate pickup. Receipts are cash inflows. Supplier payments, operating profit and net cash movement are outside this run.

The cycle checks availability at pickup time. The invoice captures the pickup rate. At close dbt assigns cost using the full day's output. An expense adjustment changes the current cost and preserves the invoice and original close.

## Bird, feed and cost ledgers

```mermaid
erDiagram
    FLOCK ||--o{ BIRD_EVENT : experiences
    BIRD_EVENT ||--|{ BIRD_LINE : moves
    SHED ||--o{ BIRD_LINE : receives
    FEED_PURCHASE ||--|| FEED_MOVE : receives
    MILL_BATCH ||--|{ FEED_MOVE : transforms
    FLOCK ||--o{ FEED_MOVE : consumes
    EXPENSE ||--|{ EXPENSE_SPLIT : allocates
    FLOCK ||--o{ FLOCK_RELEASE : releases
    SHED ||--o{ FLOCK_RELEASE : houses
```

The purchase, mill and flock relationships apply to their respective movement types. The SQL placement view uses half-open event intervals. Case A has no invented calendar dates. Its full transfer credits the original shed and debits the destinations in one database transaction. The guard blocks negative quantities and mixed cohorts. A physical discrepancy requires a linked adjustment and reason to change book stock.

The expense allocation grain is source × day × flock × shed × rule version. Date apportionment and shed splits both use differences of rounded cumulative shares. The day-specific Case B expenses have no shed identifier and follow the fixture's live bird-day split. The first close in `ops.cost_pool` remains immutable. `fct_cost_pool` independently sums issue values, expense allocations, later differences and release lines.

## Formulas and scope

- Track each flock from arrival. Farm closing birds = opening + arrivals − deaths − culls − external sales ± documented corrections. Internal transfers must net to zero birds and zero new cost. Retain accumulated rearing cost by flock, split to destinations by surviving birds and reconcile physical counts.
- Keep purchase invoice, receipt and actual issue separate. Normalize tonnes at 1,000 kg each. Moving average per item and store = remaining value plus new landed cost divided by combined kg. Value issues at that average.
- Mill usable kg + measured loss must equal actual ingredient kg for this test. Cost per usable kg = (ingredient issue value + conversion costs) ÷ usable output. Charge production at final feed issue. Charging purchases or mill inputs again overstates cost. Exclude absorbed mill power and labour from overhead.
- Allocate direct costs first, calendar-day costs over the service period, then shared costs by documented drivers such as bird-days. Preserve estimates and adjustments. Charge a bill difference once. Show operating production cost and the separate release of rearing cost. Keep family rent, owner capital, assets, debt, interest and by-product sales distinct.

## Phase 3.1 · Feed evidence and revised owner context · 2026-12-29

This section supersedes the earlier shed-layout uncertainty and the general assumption that any issue means feed consumed. The owner confirms four layer sheds with **40,000 birds in total** plus separate rearing accommodation. No individual shed limit or rearing shed count is confirmed. A flock retains its identity through movement. Bag stock follows its location until transferred. Check occupancy at use.

- Keep individual receipt and run lots separate unless physically mixed. Book valuation follows a declared traced or pooled group. A lost sticker changes confidence only. Keep possible origins of a real mixture, with no invented draw split.
- A transfer carries equal and opposite kg and paise. A load moves stock into a combined equipment account. Remove measured dispensing or supported disappearance once. Known losses and removals have separate legs. A bag count estimates loading only when other outflows are reconciled.
- For each interval use one management charge in priority order of dispensing, reconciled equipment disappearance, loading, then a provisional net delivery. Leave use unknown when evidence stops at a load or delivery. Preserve an explicit zero separately from a missing check. A delayed count can replace a proxy. With multi-day gaps, show the interval difference and withhold unsupported daily allocation.
- Retain the original day close. Compare current cost against original plus feed revisions and expense adjustments. Costs lacking material inputs remain incomplete. Egg denominators, FIFO valuation, posted revenue and settlement rules continue unchanged.
- See [formulas, workflow and assumptions](BAGGED_FEED.md) and [DBeaver checks](../sql/03_bagged_feed.sql). Direct issues remain the historical basis of the original Phase 3 cycle.

## Phase 4 · Reconciliation and feed reporting · 2026-12-29

- Treat the three histories as alternatives. Reconcile one organization, farm and business date at a time. Costs are posted in integer paise. Physical kg use exact decimals. Apply the Asia/Kolkata clock before checking the two collection slots and pickup availability. An untimed pickup follows collections in the existing synthetic convention.
- Check opening birds plus signed changes by flock and shed. An internal move changes neither farm headcount nor carrying value. On the final rearing day the original shed receives feed before transfer. Laying feed days use release records. Validate both against the bird lines. No feed is due on vacant or settlement days.
- Track a shed-day even if no report arrives. Distinguish absent, observed without a price, explicit zero, provisional and unknown use. A provisional price may coexist with unknown use. Never replace missing use with delivered kg or zero. A farm total for supported use requires all expected sheds. Calendar period rates require complete non-provisional coverage. Covered rates divide matched sums only, with the denominator labelled.
- Report quantity and carrying value at one cutoff per store, item and valuation group. A load moves stock into equipment. A proxy charge creates no additional withdrawal. Unobserved equipment quantities remain unresolved book balances. Latest observations can be older than the cutoff. Compare counts with book stock immediately before the correction. Do not infer a physical split of mixed equipment from origin candidates.
- Allocate a rearing share once per laying day. Add the selected laying charge and service expenses including true-ups. Reconcile egg inventory as opening value plus production less unassigned cost, FIFO sold cost, valued losses and other valued removals. Match pickups to effective terms and original quotes. A value-dated payment reduces the invoice balance once. Report egg gross profit, shortages, spent hens and cash movements separately.
- Use the [worked review](PHASE_4.md) to see how missing evidence, provisional days, the mix of purchased and milled feed and payment timing change the interpretation. These checks do not resolve the pending owner assumptions in ADRs 010–015.

## Phase 5 · Periods and receivables · 2026-12-30

- Use one farm and one time scale. Day, Monday week and calendar month overlap. Choose the actual last reported date for closing balances. A period can have every calendar date and still lack acceptable feed evidence. Compare provisional shed-days with distinct farm dates. Treat edge weeks as partial even when the recorded days have full evidence.
- Agreeing counts confirm the same stock once. Keep all count IDs. A conflict leaves the physical reading unknown and preserves the book position. Only a linked movement with a matching source and item changes feed stock. A matching egg or feed count needs no correction.
- Match the agreement on the dispatch, including its start date and excluding its end date. Flag overlapping applicable terms. Preserve invoice prices and effective quote revisions. Payment timing cannot change sales.
- Buyer close is opening plus invoiced egg sales less applied cash and bank receipts. A due invoice becomes overdue the following calendar day. Count payments through the chosen value date only. Unapplied money must be investigated. Never sum a whole receipt once per invoice allocation.
- Divide summed production cost by summed commercial or collected eggs. Keep the laying-feed component visible. A zero numerator is a valid zero with a positive denominator. An undefined rate leaves known cost or sales intact. For supported use, restrict numerator and bird-days or commercial eggs to the same evidence. Shares use only identified purchased or milled kg. Report pooled sale profit at the farm or buyer, separate from shed cost.
- The [Phase 5 guide](PHASE_5.md) shows the grain, source relationships and first manual checks. The [dbt contract](../analytics/models/analytics.yml) records field units and aggregation rules.
