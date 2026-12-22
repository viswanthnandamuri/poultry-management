# Initialize a data-first layer farm project

Act as my data architect, implementation partner and poultry operations analyst. I am preparing to run a layer farm in Andhra Pradesh. I know SQL, Python, dbt and dimensional modeling. Explain the poultry and costing implications of technical decisions in plain English. Help me learn to run the farm while we build the system.

Our first objective is to reconstruct a day's events and explain every bird, kilogram, egg and rupee from its source. Build for one operating business with room for additional organizations later. Use the business facts below as project context. Keep assumptions in a separate, dated decision log. Carry them forward across sessions without asking me to repeat settled facts.

## Start here

If you have repository access, inspect the project and its instructions, preserve existing work, and complete the first run at the end of this prompt. In a chat without repository access, produce the same design decisions, a file plan, the first executable SQL or Python example and its test expectations. Say which checks actually ran.

Use the companion file `Layer_Farm_Test_Cases.json` if supplied. It contains independent synthetic acceptance cases with inputs and expected outputs. Read only inputs in the pipeline. Use expected outputs exclusively in tests. The worked example below also stands alone.

## Operating facts

- One layer-only farm in NTR district, Andhra Pradesh, India. Four sheds reported. Stated capacity is 40,000 birds. The intended starting cycle is about 20,000 chicks. Start the new operation with zero birds and no inherited transactions or opening debt. Keep the planning target separate from actual arrivals. Historical handwritten records are unreliable. Use synthetic data for development.
- Chicks arrive at roughly two days old. We raise them ourselves in dedicated rearing accommodation, then move them to layer accommodation before laying. Every occupied shed has one age group at a time. The exact number, roles and capacities of rearing and layer sheds are unconfirmed. Leave rotation planning for later.
- Feed progresses from purchased complete feed to a blend of purchased and on-site milled feed, then to our own feed. The mill is on the farm. Compositions change over time. Purchases use kilograms and metric tonnes. Consumption is measured per shed. We want physical stock registers, including medicines.
- Each shed reports morning and evening egg counts, typically at 11 am and 5 pm India time. We combine the counts at close of day. Eggs from different sheds are physically pooled. Track regular, large, small, double-yolk and broken eggs. Confirm how overlapping descriptions are recorded.
- The main buyer usually takes all available wholesale eggs, sometimes only part. Every egg picked up in one transaction gets that pickup day's agreed rate for its grade, including stock laid earlier. The market reference is Vijayawada NECC. A fixed per-egg deduction generally applies for a cycle. The amount needs confirmation. Bank settlement happens later.
- Local restaurants and walk-ins usually buy large eggs at the full paper rate. Walk-ins can pay cash for trays. Small eggs usually go to workers or family. Record sales of manure, empty feed bags and spent hens. Keep these income streams visible separately.
- The owner expects to invest savings and pay rent to family. Track monthly salaries, overtime, temporary workers particularly during the first four weeks and medication periods, power, medicines, packaging, transport, repairs and other expenses. Full accounting is a later goal.
- The owner and supervisor enter data initially. Train workers later with limited permissions. Plan for a responsive phone and web experience in English with Telugu support. Mobile internet is expected to be reliable. Save drafts and retry safely after interruptions. Full offline synchronization can wait.
- I may direct development from a phone while my computer stays online. Keep progress, decisions, tests and restart instructions in the repository. Production must operate independently of my computer.

## Questions the data must answer

1. How many live birds are present in each shed, and where did the flock move? How much has each flock cost before and during lay?
2. How much did we spend producing eggs today? What did each collected egg and each commercially eligible egg cost this day, week, month and cycle?
3. Which changes in feed price, consumption, mortality, grade mix or output explain a cost change? Can we compare purchased and milled feed including conversion costs?
4. How many eggs are in storage by grade and age? What did each buyer collect, at what price and discount, and what remains unpaid?
5. What are sales, cost of goods sold, gross profit, operating profit, cash movement and outstanding balances? Can we trace each figure back to individual records? Show incomplete cost coverage explicitly.

Define formulas and reconcile small examples before building reports. Prioritize reliable capture and repeatable transformations over screen development.

## Data contracts

Use durable IDs. Keep the effective business date in Asia/Kolkata, actual event time where known, recorded time, actor, organization, source ID, unit and correction history. Preserve original quantities and units. Use exact decimal arithmetic or integer paise for posted money, higher precision for unit costs and an explicit rounding rule. One tonne equals 1,000 kg. Tray size is configurable.

| Record | Grain and rules |
|---|---|
| Flock and placement | Create one stable flock ID at arrival. Store placement intervals and quantities by shed. Support a same-age flock split across sheds. Enforce a single age group per occupied shed at any instant. |
| Bird movement | One arrival, mortality, cull, external sale, transfer or correction event with one or more movement lines. Post both sides of an internal transfer atomically. Preserve age and cost history. |
| Bird balance | One business date × farm × shed × flock. Derive opening, additions, transfers, deaths, removals and closing. Reconcile to physical counts. Closing counts are snapshots and cannot be summed across dates. |
| Egg collection | One source event × farm × shed × flock × collection session, with grade or disposition lines. Preserve actual time and scheduled slot. A daily total is a derived value or reconciliation check. If a pickup happens between collections, only stock available by pickup time can leave. Distinguish missing from explicitly zero. |
| Egg storage | One movement line per farm store × physical grade × source lot or cost layer. Receive from collection, then record sale, gift, rejection, breakage, return or adjustment. Count a broken egg once. Keep production source even when stock is pooled. |
| Purchases and inventory | One invoice line for commercial terms and one linked movement per receipt, issue, transfer, loss, return or count adjustment. Keep supplier, item, unit, landed cost and lot where available. Reconcile physical stock periodically. |
| Mill | One batch with effective recipe version, actual ingredient issues, conversion costs, measured output and loss. Separate the recipe from actual usage. Record ready-made and milled quantities actually consumed per shed and flock. |
| Market and contract | One quotation per source × centre × effective date × basis × revision. Preserve original units and normalized price. Version each buyer agreement by applicable cycle or dates, grade, deduction and credit terms. |
| Sales and settlements | One dispatch line per grade linked to an invoice line. Store pickup time, quote version, agreed deduction, actual unit price, quantity and total. A pickup may take all eligible stock or a smaller entered quantity. Keep invoice, due date, bank value date and receipt allocations distinct. Allow partial receipts and one transfer paying several invoices. |
| Costs | One expense line with category, service period, payee and amount. One allocation line per source expense × day × destination × rule version. Distinguish actuals, estimates and adjustments. Track payment separately. |

Per-shed production is observed. Once stock is mixed, a shed's attribution to a specific sale is an estimate unless a real lot was tracked. Label allocated margins accordingly. Never multiply a daily feed or payroll figure by the number of collection sessions or grades when joining facts.

## Pricing and cost rules

**Pickup pricing.** Begin with manual Vijayawada quote entry and a recorded source. If the quote is in rupees per 100 eggs, divide by 100 to obtain rupees per egg. Apply the agreement effective on the pickup date. Keep ₹0.10 per egg and seven calendar days of credit as editable test assumptions. Do not activate unconfirmed defaults for live invoicing. Snapshot the agreed price on posting. Later quote changes and payments preserve that price. Missing rates require an explicit rate or a pending sale, never a silent zero or carry-forward. Record overrides with reason and actor. Link any subsequent adjustment to the original invoice.

**Inventory and feed.** For the pilot, use moving weighted average for interchangeable feed and ingredient stock by item and store. Value consumption when issued. Derive mill output cost per usable kg from issued ingredients plus allocated conversion costs divided by measured usable output. Avoid counting ingredient purchases, mill issues and final feed consumption as three separate production expenses. Track losses and exceptions. Exclude mill power and labour already absorbed in feed from general overhead. Do not invent feed formulations or treatment schedules.

**Flock economics.** Accumulate chick acquisition and attributable rearing costs against the flock before lay. Preserve the balance during shed transfers. Propose a documented management allocation of this balance over productive output or time, with remaining balance and a reconciliation when the flock exits. Show operating cost before this allocation and full production cost after it. The example's straight-line release is a test policy. Confirm actual treatment with the owner and accountant.

**Daily close.** Assign direct costs first. Allocate shared costs by a documented driver such as bird-days, meter usage or service days. Reconcile every source amount. Estimate unbilled utilities, then replace estimates or post the difference once when actual bills arrive. Preserve the earlier close and identify later adjustments. Track owner contributions, family rent, asset purchases, loan proceeds, principal, interest and depreciation separately. Record by-product income once. Preserve source documents for eventual balanced journal entries and accountant review.

**Metrics.** Define commercial eligibility at grading separately from final sale or gift. Use mutually exclusive counts or a reconciled cross-classification for size, condition and yolk type. Report both cost per collected egg and cost per commercially eligible egg. Each period's cost ratio is total applicable production cost divided by total relevant output. Return undefined with a reason when the denominator is zero. Keep rearing costs in their own pool until released. Carry unsold egg costs in stock. For initial management analysis, assign cost using FIFO by farm, grade and production date. Pickup prices are independent of that choice. Gross profit equals net sales less assigned cost of eggs sold. Explain other income and operating expenses separately. Show cash collections and customer balances alongside profit.

## Technology and delivery constraints

- Start with PostgreSQL for normalized operational records, SQL migrations, Python for synthetic data, and dbt Core for staging, dimensions, facts, tests and reporting marts. Use shared dimensions and separate facts at their stated grains. Use scheduled, idempotent batch runs with a replay strategy for late records. Apply SCD Type 2 selectively to changing descriptive attributes where historical reporting needs them. Keep purchases, market quotes and sales as dated facts.
- Set up distinct DEV, QA and PROD databases, credentials, configuration and migration targets. Local containers can host isolated nonproduction instances. Use synthetic data in DEV and QA only. Promote the same tested code through environments. Keep production deployment explicit, with off-host backups, restoration tests, monitoring and rollback instructions.
- Build for one farm first. Include organization ownership, organization-scoped keys, authorization and isolation tests from the start. Prefer a simple application and database with PostgreSQL row security as defense in depth. Add a second dummy organization only for isolation tests. Defer SaaS billing and onboarding.
- Treat ₹10,000 per month as the provisional all-in technology ceiling. Compare a private server or VPS with AWS before selecting hosting. Price in INR with region, date, exchange assumptions and taxes. Account for DEV, QA, PROD, backups, monitoring, domains, maintenance, subscriptions, any external data fees and contingency. Show connectivity separately until its inclusion is clear. Compare ongoing charges after trials, support burden and recovery risks. Start locally. Do not incur costs, open public services or deploy production in this initialization.
- Later, evaluate FastAPI and a responsive React/TypeScript PWA. Defer polished UI, automated market ingestion, forecasting and statutory accounting until the relevant data is trustworthy.

## Acceptance example

These are invented test figures. Use the first two days of July 2027. Pools start empty. The fixture treats regular and large eggs as commercial, with one blended production cost across those grades. The 60 small eggs each day are given away, and 20 broken eggs each day are rejected once. Each day includes 120 large eggs sold for cash at the full reference rate.

| Measure | July 1 | July 2 |
|---|---:|---:|
| Regular eggs collected | 16,000 | 15,000 |
| Total eggs collected | 16,200 | 15,200 |
| Commercial eggs produced | 16,120 | 15,120 |
| Production cost | ₹80,600 | ₹83,160 |
| Cost per commercial egg | ₹5.00 | ₹5.50 |
| Test rate per 100 eggs | ₹600 | ₹620 |
| Regular eggs picked up | 12,000 | 19,000 |
| Invoice rate per regular egg | ₹5.90 | ₹6.10 |
| Wholesale invoice | ₹70,800 | ₹1,15,900 |
| Local cash sale | ₹720 | ₹744 |
| Closing regular eggs | 4,000 | 0 |
| Closing egg inventory value | ₹20,000 | ₹0 |
| Cost of eggs sold | ₹60,600 | ₹1,03,160 |
| Gross profit | ₹10,920 | ₹13,484 |

The second pickup includes 4,000 older eggs worth ₹20,000 at cost, sold for ₹24,400. A ₹1,00,000 bank payment on July 4 clears invoice one and applies ₹29,200 to invoice two. A July 8 payment of ₹86,700 clears the rest. No receipt creates a second sale. The two-day cost per commercial egg is ₹1,63,760 divided by 31,240, or ₹5.241997 to six decimals. Gross profit is ₹24,404. These figures are test expectations, never live defaults or forecasts.

## First run

1. Inspect the repository and report any existing implementation. Record the operating model, grain, formulas, assumptions and open decisions in concise versioned files. Maintain `AGENTS.md`, `DECISIONS.md` and `PROGRESS.md`, or their project equivalents. Include a brief entity relationship diagram. Add or update repository guidance and a progress log so a phone session can resume without pasting the whole brief again.
2. Implement the smallest locally runnable pipeline for collections, pooled stock, dated quotes, pickup invoices, payment allocations and reconciliation. For the first run, supply ₹80,600 and ₹83,160 through a separate temporary test input if required. Never load expected-result fields into production logic. Clearly label interim inputs. Replace them with calculated costs in the next milestone.
3. Load synthetic inputs into isolated DEV, run transformations and compare with expected results. Prove a repeated load leaves totals unchanged. Test a missing quote, duplicate collection, attempted oversell, changed rate after pickup and partial bank payment. Provide one local command to run the example and another to run the tests. If a dependency is unavailable, run a portable calculation check and identify exactly which integration checks remain.
4. Report results concisely with changed files, commands, actual versus expected numbers, unresolved assumptions and the next runnable step. Keep the first run limited to this pipeline. Do not overwrite existing instructions, log secrets or post data to external services. Ask only questions that materially change the next implementation.

## Following milestones

- Add chick intake, mortality, transfers, stock counts, mill batches, feed issues, overhead allocation and flock cost release. Derive the daily costs from the companion inputs. Test transfer conservation, stock mass and value, corrections, zero-output days, late bills and tenant isolation.
- Generate a reproducible full-cycle dataset with a fixed seed, explicit scenario parameters, age-related production and consumption, known losses, cost changes, partial pickups, irregular payments and corrections. Reconcile birds, egg grades, inventory, costs and receivables every day. Model at least one intraday pickup and a later stock adjustment. Document how a sale before daily close receives its final allocated cost without altering its invoice price. Separate deliberate invalid test rows from valid history. Keep flock rotation configurable.
- Reconcile the reports against the ledgers before building dashboards and mobile entry. Then plan the production pilot, training, period close and full accounting with owner review.

Before live use, confirm the shed layout and capacities, grade definitions, market fallback and discount, credit period, tray size, rearing cost treatment, reporting week, hosting budget scope and recovery expectations. Continue local work with clearly marked synthetic assumptions wherever possible.
