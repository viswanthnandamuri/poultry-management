# Decision log

## 2026-12-21 · Milestone 1

### ADR 001 · Separate source records from reporting · Accepted for development

Use PostgreSQL tables for immutable business records and dbt views for derived balances. Python handles the input contract and one atomic posting per farm, serialized by a farm advisory lock. Exact retries compare stored values. A changed payload against an existing key fails. A second source for the same collection slot is also invalid. Version quotes by adding a row.

This makes double entry detectable when a phone retries. Views recompute from source after a load. Historical adjustments, prior close versions, late-bill replay and live draft recovery require explicit work before operation. Future corrections should link to the original event with actor, time and reason. Rebuild affected layers forward from the earliest changed date and preserve posted invoice rates.

### ADR 002 · Split physical stock, cost and price · Accepted for the pilot

Pool by farm, store and physical grade. Keep collection provenance in the source. Assign pooled cost FIFO by grade and production date. A buyer pays the agreed pickup-day rate, including stock carried from an earlier day. July 2's 4,000 older eggs illustrate the risk. Using July 1's ₹5.90 instead of ₹6.10 understates the invoice by ₹800. FIFO is a costing assumption. Specific shed-to-buyer margins would be estimates without tracked lots.

The fixture has a single grade per pickup and one dispatch per invoice. A multi-grade invoice will need a header and multiple keyed lines before live entry. Snapshot price, due date and immutable agreement/quote references. Later receipts affect outstanding debt only.

### ADR 003 · Cost coverage · Temporary test policy

Use ₹80,600 and ₹83,160 from `fixtures/interim_costs.json` as the only daily production amounts for this first run. Both are supplied test values. Reconciliation proves their flow through inventory and cost of sales. It cannot establish whether the farm actually earned the result. Replace these inputs with derived feed, period expenses, direct expenses and flock cost release in milestone 2. Never add those amounts to the temporary totals.

Proposed pilot rule for rearing is straight-line release from first productive day over a reviewed productive life, capped at the remaining balance. The fixture uses 360 days. Low output increases cost per eligible egg even with unchanged daily release. Show cost before and after release and reconcile any residual when the flock exits. Owner and accountant approval remains open.

### ADR 004 · Isolated environments · Accepted for local synthetic runs

Use throwaway PostgreSQL clusters, distinct databases and generated credentials per run. The migration owner owns the tables. Tenant logins can read and insert in their own organization through row security. The views check the caller's permissions. The extra tenant exists only during isolation testing. The local login name doubles as organization ID. Separate human users, least-privilege posting procedures and production roles remain future work.

No production login, connection target or deployment exists. The local database can be discarded and rebuilt from a known Git revision. Before a live pilot, compare VPS and AWS against the provisional ₹10,000 monthly ceiling, including region, date, INR exchange basis, tax, post-trial pricing, all environments, maintenance, subscriptions, feeds, monitoring, backups, domains and contingency. Show connectivity separately. Require independent hosting, explicit migration promotion, off-host backups, a tested restore and rollback procedure, monitoring and agreed recovery targets.

### Fixture assumptions and decisions awaiting confirmation

| Working assumption for synthetic tests | Owner decision and consequence before live use |
|---|---|
| Case B starts later with S2 and S3 occupied and zero eggs and receivables. Case A starts independently. | Verify usable shed roles, capacities and placement limits. Four reported sheds and 40,000 stated capacity do not prove the rearing and laying plan fits. |
| Two sessions at 11:00 and 17:00 IST. Missing pickup times follow the evening count. | Capture actual pickup and collection times. Wrong ordering can allow stock to leave before it exists. |
| Regular and large qualify. Small eggs are gifted. Broken eggs are rejected once. Double-yolk count is zero. | Decide how size, condition and yolk overlap. Counting a large double-yolk egg twice inflates output and lowers apparent unit cost. |
| Vijayawada quote per 100. W1 regular deduction 10 paise, seven calendar days. Walk-ins pay full rate. Thirty eggs per tray. | Confirm source, fallback, buyer terms, eligible grades and tray size. Ten paise across 31,000 wholesale eggs changes revenue by ₹3,100. |
| Daily close and a bounded two-day production period. | Confirm reporting week, rearing policy, treatment of zero-output costs, budget scope and recovery objectives. |

## 2026-12-23 · Milestones 2 and 3

### ADR 005 · Independent cases and calculated costs · Accepted for development

Supersede the temporary input in ADR 003. Scope Case A under a separate synthetic farm key ending in `:A`. Use event steps for its undated mortality and placement intervals. Case B starts at its own explicit opening. The cycle uses a third, isolated history. None of these histories may be summed as business transactions.

Value feed at issue using the current item and store balance. Include measured mill loss and conversion cost in usable output. Split overhead by service days, then by live birds. Preserve source expense and first close. For an actual bill against an estimate, allocate the difference between rounded actual and original amounts. A unique reference prevents applying it twice. Keep zero-output costs visible in an unassigned bucket until management approves treatment.

### ADR 006 · Full-cycle scenario · Synthetic assumptions only

Generate a dated single-flock history from an explicit seed, age curves, configurable shed mapping and allocation weights. Use an aggregate mill input to exercise mass and value without specifying a formulation. The default transfer happens after the final rearing issues and before first lay. Daily mortality precedes feed issues and collection. Charge the rearing pool across configured laying days with a cumulative rounding rule, with zero remaining balance at modeled exit. The productive period, yields, costs and losses require owner review before operational use.

During this scenario all large eggs sell locally and all regular eggs go to the wholesale buyer. Small and double-yolk eggs are gifts, and broken eggs are rejected once. The destination for double-yolk eggs remains unconfirmed. Keep any later shortage as an accountable inventory loss at FIFO cost. It does not reduce the number originally collected or change the invoice.

### ADR 007 · Scope of financial close · Accepted for development

Keep egg gross profit separate from spent-hen income, egg storage loss and feed count variance. Only egg receipts settle egg receivables. Continue the calendar until the last payment instead of forcing cash to arrive at exit. Feed on hand remains an asset pending a later issue, return or documented disposal. No payment terms for hens, suppliers, payroll or capital are inferred. Overall profitability and funding requirements remain open.

### ADR 008 · Reproducibility and query execution · Accepted for development

Use the same PostgreSQL ledger and dbt views for the full cycle and both supplied cases. Refresh planner statistics on each disposable database and materialize expensive shared inputs inside FIFO queries. This prevents repeated execution of window calculations on larger histories. Export sorted rows without audit clocks, retain clocks in the ledger, and use fixed ZIP timestamps. DEV and QA artifacts can then be compared directly.

**Observed exception for seed 20271223.** The ready-feed transition left 197 kg on hand. Preserve the quantity and ₹6,697.49 book value for investigation. Evaluate a smaller final order and an explicit stock disposition in the next analysis. Do not silently expense or consume the balance.

### ADR 009 · Persistent local PostgreSQL for validation · 2026-12-23 · Accepted

The owner wants to inspect records in DBeaver and carry the same data into subsequent work. Retain the Phase 3 cycle in a dedicated local `layer_dev` cluster. Keep short acceptance cases and alternative seeds isolated to avoid duplicate dates and misleading totals. Migrate incrementally with recorded checksums. A dbt rebuild can refresh the reports without replacing inputs. A separate reader role can trace source lines and calculated views while the two private roles retain write access through a local socket.

The existing local PostgreSQL distribution avoids a second installation. Only 127.0.0.1 port 55432 accepts DBeaver connections. The saved profile uses a private reader-only PgPass entry on this Mac. No startup agent, remote access, public network listener or paid hosting was added. After a reboot, use the Mac launcher. This is a synthetic development copy and does not satisfy production recovery requirements.

## 2026-12-29 · Phase 3.1

### ADR 010 · Evidence and inventory boundaries · Confirmed workflow, development policy

The owner confirmed four layer sheds together hold 40,000 birds, with separate rearing accommodation. Per-shed capacities and the number of rearing sheds remain unconfirmed. Staff currently record bags delivered. Tipping into a hopper is reported, while equipment, residual stock and dispensing measurements need field verification.

Keep `ops.feed_move` as the signed inventory ledger. Extend its links to submission, physical lot, pack changes and valuation group. Transfers and loads carry value across locations. A provisional management charge never creates another stock withdrawal. Unobserved hopper outflow stays unreconciled. Using deliveries alone to claim measured consumption would conceal differences in shed and hopper carryover and bias daily margin.

### ADR 011 · Traced lots, pools and measurement · Accepted for tests, operating policy pending

Use identified carrying cost for traced management lots and the existing moving weighted average for explicitly interchangeable groups. Keep the policy fixed per item in the adapter. A common room or a missing label cannot establish a physical blend. Record possible origins of actual mixtures. For the sample, use one mixed equipment pool per shed. Confirm actual line boundaries, bag weights, opening balances and accounting treatment with the owner before relying on them.

Prefer a valued meter reading, then a reconciled disappearance, then a logged or count-derived load, then net delivery. Show uncertainty even when a provisional price is available. Missing dates require an interval review. Withdraw superseded proxies, retain original calculations and block incompatible rewrites of posted movements. This leaves unresolved days visible instead of moving their entire cost into the next count date.

### ADR 012 · Experiment isolation and recovery · Accepted for local development

Keep `NTR-CYCLE` and its original exports. Add independent `NTR-BAGS-HIDDEN` and `NTR-BAGS-VISIBLE` histories under the same synthetic organization for manual comparison. This extends ADR 009. The separate keys make the cost effect reproducible but require explicit filtering everywhere. The last three laying days change while the rearing pool and commercial records remain comparable. Save a private PostgreSQL dump before the first upgrade and test restoration on a temporary cluster. No production migration or deployment is authorized.

### ADR 013 · Batch barcodes and permanent shed identifiers · 2026-12-29

**Owner preference confirmed for future development. Implementation deferred.** Use reusable lot identifiers for raw purchases and finished batches. Print as many copies of one batch label as needed. A permanent shed code follows the building across flocks. Each real operation gets its own transaction ID and each movement leg remains unique. A retry reuses the original submission.

Manual entry and scanning will share the same posting, stock, valuation and cost rules. This preserves partial withdrawals and prevents retries from duplicating stock or cost. Batch labels keep handling simple but cannot identify the path of a particular bag. Revisit serialization only if a specific need justifies the extra work. See the [workflow and compatibility review](docs/BATCH_BARCODES.md). No barcode format, equipment or integration has been selected.

## 2026-12-29 · Phase 4

### ADR 014 · Independent close and reporting grain · Accepted for local development

The owner completed Phase 3.1 validation and authorized Phase 4. Keep one synthetic history per farm ID. Compare PostgreSQL reports to a separate Python calculation from operational records under one read-only snapshot. Preserve identifiers, transaction dates, original invoice terms, full paise and signed quantities. A chronological queue independently checks pickup availability and FIFO allocation. A duplicate join, absent mandatory check or unexplained difference fails the run. Uncertainty with an explicit provisional charge remains visible for review. This adds computation and a second implementation to test. It lets the reviewer distinguish a reporting error from an observation that was never made. No schema migration or change to the ZIP contract.

### ADR 015 · Feed coverage and snapshots · Development policy, field rules open

Use dated birds before the rearing transfer and daily releases in lay to define feeding opportunities. An observed zero can satisfy an observation. Missing evidence cannot. A transfer and hopper load are internal movements. Charge only one supported use or provisional basis per occupied shed. Hold back unqualified calendar rates if an expected shed-day is absent, unpriced or provisional, or an unexpected row occurs. Keep the observed-only rate for standalone Phase 3.1 examples without calendars and expose a confirmed rate separately. Stock changes can be added over time. Book balances are taken once at cutoff and retained even when a hopper estimate has already been charged. Requiring physical confirmation avoids attributing mixed or unobserved kilograms to individual lots.

[ADR 008 sensitivity](docs/PHASE_4.md#adr-008--smaller-last-order) keeps every issue fixed. Reducing the final order by 197 kg at ₹34/kg releases ₹6,698 of purchase value and removes ₹6,697.49 of closing inventory. The issue-cost difference is ₹0.51. No write-off or savings assumption was posted. Confirm supplier increments, reserve requirements, shelf condition, equipment boundaries, real pack weights and pooling eligibility with the owner. The Monday reporting week and first two complete laying months are analysis choices.

## 2026-12-30 · Phase 5

### ADR 016 · Count identity and evidence · Accepted for development

An observation is keyed by source ID. A correction link is optional and is never the identity of a count. Retain feed item in the link. Group repeated checks before joining the day's stock movements. With no intraday evidence that establishes order, preserve every ID and flag the disagreement instead of choosing the newest recording. Otherwise rereading the same stock can multiply assets and alter inferred cost. A matching count adds no kg or value. Missing correction links for real discrepancies remain exceptions.

### ADR 017 · Business dates, contracts and collections · Development policy

Use Asia/Kolkata business dates and Monday weeks with ISO year. The week boundary is an analysis convention pending owner confirmation. Fill calendar gaps and distinguish future service or due dates from observed operation or payment dates. An invoice due today is current at close. Its remaining balance becomes overdue tomorrow. Early allocations reduce the amount entering overdue, later ones reduce it on value date. One allocation fact and a separate receipt balance expose both split payments and unapplied money. Match original agreement versions by posted ID. An overlap is a review error and never selects replacement terms. This preserves the history of pickup prices and buyer credit exposure.

### ADR 018 · Reporting grain and coverage · Accepted for local development

The owner accepted Phase 4 at `2e3650e`. Keep the existing PostgreSQL ledgers and dbt views. Seven additive reporting views include the separate receipt check. Reuse `ops.farm`, `ops.flock` and `report.dim_grade`. Farm and flock attributes are already keyed and accessible. Shed capacities and conformed feed-item attributes are insufficient for extra dimensions. Keep daily quotes and purchases as dated transactions. The views cost more query time than stored summaries but avoid a second set of balances and preserve late corrections.

Sum matched inputs by farm, period and optionally shed, flock and stage. Separate partial calendar windows from missing or provisional evidence. Compute unit rates after summing, round to six decimals, and retain unknowns. A provisional delivery can support a management cost while physical use is unknown. Only the farm or buyer can report realized margin from pooled eggs. The [review guide](docs/PHASE_5.md) covers interpretation. Net profit, financing, free cash flow, actual credit terms and operating thresholds remain outside the validated scope.
