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
