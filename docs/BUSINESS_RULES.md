# Operating model and reconciliation

## Owner context

One layer business in NTR district, Andhra Pradesh, starts with zero birds, no inherited transactions and no opening debt. About 20,000 chicks is a plan. Record arrivals from source events. Four sheds and 40,000 stated capacity await a usable layout. Chicks arrive around two days old and move from rearing to layer accommodation. Each occupied shed holds one age group. One flock can span multiple sheds.

Feed moves from purchased complete feed through a blend to farm-milled feed. Track consumption per shed and stock for feed, ingredients and medicines. The farm counts eggs twice daily by shed and pools them physically. A regular wholesale buyer can collect some or all available eggs. Local customers often buy large eggs. Workers and family may receive small eggs. Keep other income from manure, empty bags and spent hens separate. Owner and supervisor enter data initially. Later worker access should be limited, with English and Telugu support.

The [decision log](../DECISIONS.md) separates the synthetic choices from those facts. All examples below use Case B alone.

## Implemented grains

Each operational key includes organization and farm. Rows carry recording time and the synthetic login as actor. Event time and business date are distinct. All business dates use Asia/Kolkata. One farm has one pooled store here.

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
| Cost pool and layer | One temporary cost per production day. One pooled layer per store, grade and production day. Use allocated layer value when summing across grades. |
| Quote and agreement | Provider, market, effective day, original basis and revision for quotes. One agreement version per ID with buyer, grade and effective interval, excluding its end date. |
| Dispatch and invoice | One source ID per pickup and grade in this case. Keep original unit, conversion, single eggs, buyer and pickup time if supplied. Invoice retains the quote revision link, deduction, agreed unit price, amount and due day. |
| FIFO issue | One outgoing event × grade × contributing layer. Quantity and cost are allocated together. |
| Receipt and allocation | One cash or bank receipt on value day. One allocation per receipt and invoice. A transfer can settle several invoices from the same buyer. |
| Reports | One stock snapshot per store, grade and production day. One buyer balance per activity day. Daily farm totals and one bounded period with later settlements. Never sum snapshots over dates. |

## Close and formulas

1. **Count each egg once.** Collected = sum of all mutually exclusive grade counts. Eligible = regular + large here. Per grade, closing = opening + collections − dispatches − gifts − rejects. Check the running quantity after every event, including between collections. Unspecified pickup times have only the fixture's relative order. The adapter requires a whole day's complete input.
2. **Set the price at pickup.** Convert the original INR quote to paise per egg by multiplying by 100 and dividing by its basis in eggs. Subtract the agreed paise and round half up to a whole paise per egg. Multiply by dispatched eggs. Due day = pickup day + credit calendar days. Missing quote or ineffective agreement blocks posting. A revision after posting leaves the invoice intact.
3. **Assign production cost.** The two unit costs are total production cost divided by all eggs and by eligible eggs respectively. For any period divide summed costs by summed quantities. Round displayed ratios to six decimals. Return null with a reason for a zero denominator. A nonzero unassigned pool fails close until a zero-output policy exists.
4. **Value eggs still held.** Regular and large share one daily cost per eligible egg. Gifts and rejects carry no second charge. Number eligible eggs in deterministic grade order. Each interval receives the difference between the rounded cumulative costs at its two endpoints. This allocates whole paise without losing a rounding remainder. FIFO matches cumulative receipts to issues in the same grade. Reconcile opening egg value + production cost = assigned cost of sales + closing egg value.
5. **Separate profit and payment.** Gross profit = posted net egg sales − cost of eggs sold. No returns or credit notes occur in this case. Outstanding per invoice = posted amount − allocations through value day. Allocations must equal the receipt and cannot overpay the invoice or predate pickup. Receipts are cash inflows. Supplier payments, operating profit and net cash movement are outside this run.

For a future intraday posting, reserve only available quantity and fix the invoice at pickup. Assign final layer cost at close when both sessions and the cost pool are complete. A later adjustment must preserve the original invoice and previous close.

## Next cost sources · design only

- Track each flock from arrival. Farm closing birds = opening + arrivals − deaths − culls − external sales ± documented corrections. Internal transfers must net to zero birds and zero new cost. Retain accumulated rearing cost by flock, split to destinations by surviving birds and reconcile physical counts.
- Keep purchase invoice, receipt and actual issue separate. Normalize tonnes at 1,000 kg each. Moving average per item and store = remaining value plus new landed cost divided by combined kg. Value issues at that average.
- Mill usable kg + measured loss must equal actual ingredient kg for this test. Cost per usable kg = (ingredient issue value + conversion costs) ÷ usable output. Charge production at final feed issue. Charging purchases or mill inputs again overstates cost. Exclude absorbed mill power and labour from overhead.
- Allocate direct costs first, calendar-day costs over the service period, then shared costs by documented drivers such as bird-days. Preserve estimates and adjustments. Charge a bill difference once. Show operating production cost and the separate release of rearing cost. Keep family rent, owner capital, assets, debt, interest and by-product sales distinct.
