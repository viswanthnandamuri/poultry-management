# Phase 3.1 · What happened to the feed?

**A delivery tells us where the feed went. A bag count tells us how much left the bags. A hopper check can tell us how much disappeared from the equipment.** Even a meter reading cannot prove how much the birds swallowed.

## Start in DBeaver

Run `./run db start` on the prepared Mac if needed. Refresh **Poultry Farm DEV → layer_dev → Schemas**. Open **report → Views → fct_feed_daily → Data**. Filter by `farm_id`, `shed = S2` and dates April 28–30, 2028. Times and dates here are in Asia/Kolkata.

Choose **one history at a time**. These are three synthetic versions of the same farm. Adding across farm IDs triples sales.

| Farm ID | What you can see |
|---|---|
| `NTR-CYCLE` | Original Phase 3. The simulation explicitly generates direct feed issues. |
| `NTR-BAGS-HIDDEN` | Same seed, birds, egg events, overhead, rearing releases, invoices and payments. The last three laying days use bag records. No hopper readings are provided. |
| `NTR-BAGS-VISIBLE` | Same bag movements. Two hopper closes and an initial empty check are revealed per shed. The last day still has only a delivery. |

Open [03_bagged_feed.sql](../sql/03_bagged_feed.sql) and execute one statement at a time. Query 1 compares two days of S2. Query 2 follows the April 28 production cost back to one run and three supplier lots. Expand `receipt_draws` to see the individual quantities and prices.

### What to expect for S2

| Evidence | April 28 | April 29 |
|---|---:|---:|
| Opening bag stock | 0 kg | 1,050 kg |
| Delivered | 2,100 kg | 0 kg |
| Closing bag stock | 1,050 kg | 0 kg |
| Loaded | 1,050 kg | 1,050 kg |
| Use with readings hidden | Unknown | Unknown |
| Cost using loads | ₹30,743.37 | ₹30,995.41 |
| Visible hopper at close | 43 kg | 0 kg |
| Estimated disappearance | 1,007 kg | 1,093 kg |
| Cost using hopper balances | ₹29,484.36 | ₹32,254.42 |

The 43 kg carried ₹1,259.01 into April 29. Both versions charge **₹61,738.78** for 2,100 kg across the two days. The two-day rate is ₹29.399419/kg after rounding. A day with zero deliveries can have substantial feed cost. A blank reading means the quantity is unknown.

**On April 30**, each shed receives 1,050 kg. There is no close, load or equipment reading. `basis = delivery_proxy` gives management a provisional cost. `closing_kg`, `loaded_kg` and `used_kg` remain blank. The transfer creates no feed expense in the inventory ledger. Check the bags and hopper before relying on this margin.

### Where ₹30,743.37 came from

1. The warehouse received distinct supplier lots A-121, A-122 and B-033. All three lines reference the same synthetic invoice. Two lots contain the same material. Sticker codes identify each physical lot.
2. Run `RUN-042` used ₹69,000 + ₹39,000 + ₹35,000 of actual inputs. Conversion added ₹7,700 once. Input 5,500 kg less 110 kg measured loss gave 5,390 kg of usable feed worth ₹1,50,700. The run rate was ₹27.959184/kg. Recipe targets remain separate from actual draws.
3. The mill recorded 107 bags of 50 kg plus 40 loose kg under `M-042`. Packing describes that same output. A second inventory receipt would overstate stock.
4. S2 received 30 bags of M-042 and 15 bags of purchased P-108 at 40 kg each. It closed with 14 M bags plus 25 loose kg and 8 P bags plus 5 loose kg. That implies 775 kg of M valued at ₹21,668.37 and 275 kg of P valued at ₹9,075.00. Adding them gives the shed's ₹30,743.37 load estimate. S3's matching physical load used ₹30,743.36. The one-paise difference comes from conserving the carrying value on successive withdrawals.

## What changes in cost per egg?

For each occupied laying shed, take the selected feed amount once, add non-mill overhead and adjustments, then add the day's rearing release. Sum across sheds before dividing by the farm's egg count. Eggs are physically pooled. A lot-to-shed record cannot prove which individual sold eggs came from that shed.

| April 28, 2028 | Direct baseline | Bag counts and logs | With equipment readings |
|---|---:|---:|---:|
| Feed charge | ₹59,472.61 | ₹61,486.73 | ₹58,939.43 |
| Other operating costs | ₹9,600.00 | ₹9,600.00 | ₹9,600.00 |
| Rearing release | ₹17,328.93 | ₹17,328.93 | ₹17,328.93 |
| Production cost | ₹86,401.54 | ₹88,415.66 | ₹85,868.36 |
| All eggs | 14,171 | 14,171 | 14,171 |
| Commercial eggs | 13,922 | 13,922 | 13,922 |
| ₹ per commercial egg | 6.206116 | 6.350787 | 6.167818 |

Across S2 and S3, ₹2,547.30 moved from April 28 to April 29 when hopper balances became available. The April 29 commercial cost moved from ₹6.273440 to ₹6.453156. April 30's provisional commercial cost was ₹6.093001 in both bagged versions.

The original cycle cost ₹3,17,08,989.01. Both bagged versions cost ₹3,17,12,795.36, including the last day's proxy. The **₹3,806.35 increase** reflects different inventory costs, purchased and milled mix, quantities and the final delivery proxy. Only the comparison between the two bagged versions isolates hopper timing. The sample does not establish that milling saves money. Sales and receipts stayed ₹3,32,77,192.97 each. Rearing releases stayed ₹62,38,413.17.

Current cost feeds the existing egg layers, FIFO, cost sold and margin. Prior bills, prices, payments and original daily closes stay intact. `report.mart_daily` exposes `original_close_inr`, `feed_revision_inr`, `adjustment_inr`, `feed_provisional` and `feed_incomplete`. Check both the laying day and pickup day when auditing a margin. For periods divide total applicable cost by total commercial eggs or total collected eggs. Zero denominators give a blank rate and a reason.

## How the evidence is selected

| Strongest usable evidence | Basis | Interpretation |
|---|---|---|
| Measured dispensing | `dispensed` | Metered output. Compare with the physical balance when both exist. Unknown opening value can leave the amount unpriced. |
| Verified equipment opening, load and close | `equipment_balance` | Estimated disappearance. Carry forward quantity and value. |
| Staff record the load | `logged_load` | Provisional, even if the count matches. Review any variance. |
| A complete count establishes bag depletion | `count_load` | Provisional estimate of loading. Missing bags could reflect an unreported spill or removal. |
| Only deliveries and known transfers | `delivery_proxy` | Provisional cost on net inflow. There is no observed use. |
| Missing or conflicting evidence | `missing`, `interval_only`, `withdrawn_proxy`, `unknown_lot`, `exception` | Read `problem`, `provisional` and `incomplete`. Obtain a count, price, label or supervisor review. |
| Existing issue | `simulated_direct`, `measured_direct` or `legacy_unverified` | Keep the original charge. Untagged issues have unknown use and require review. |

No basis receives a numerical confidence percentage. The records cannot justify one.

- **Bag depletion** = opening + warehouse deliveries + other shed receipts − returns − transfers out − pre-load spills − counted close. Perform the calculation per lot. `load_variance_kg` is count-derived minus logged. If a logged load and count differ, the log has priority for a load-based charge. A positive difference remains visible as inferred depletion. A disputed higher count stays unconfirmed. Investigate before relying on either.
- **Equipment disappearance** = opening equipment kg + loads − closing equipment kg − equipment losses − removals. A confirmed empty observation can establish zero. Residual present or unknown carries no invented weight. An initial positive reading needs an established carrying value. Without evidence for it, stop for review. Current implementation uses one combined hopper and line boundary per shed.
- **Across missing days**, use the preceding verified count and movements for the entire interval. Read `interval_start`, `interval_kg` and `interval_paise`. These are reconciliation totals, including any separately logged loads. Never add them to daily charges. Unsupported daily costs stay blank. A later load, return, transfer or count can withdraw a prior proxy. Earlier versions remain in `ops.feed_revision` with reason, reviewer and posting time.
- **Lost label** with 100 kg remaining out of 600 kg at ₹28 and 400 kg at ₹32 leaves 900 kg depleted. With traced lots, the cost could be anywhere from ₹26,400 to ₹26,800. No split is asserted. With an already established compatible pool the rate is ₹29.60 and 900 kg costs ₹26,640. The unresolved label remains a physical exception. Reconcile it before issuing from the disputed stock.
- **Outstanding book quantities** in `@equipment:<shed>` are loaded quantities awaiting evidence of outflow. When checks are absent, these are unreconciled book quantities. Never interpret them or the combined `closing_feed_kg` as measured hopper stock. Read `equipment_close_kg` for a physical observation. A delivery proxy or a load proxy never generates a second inventory withdrawal.
- **Period rates** use corresponding totals in `report.mart_feed_period`. Compare `covered_inr_per_kg` with `valued_use_inr_per_kg`. The former can include provisional charges. The latter excludes kg lacking a use valuation. `period_inr_per_kg` is blank if coverage is incomplete or total kg is zero. Missing coverage counts refer to reported dates. Provide a cutoff to the adapter for silent days.

## Practical phone workflow

The following labels are draft translations for field review. Start with a paper or phone register using the same fields for the owner and trained staff. [Batch barcodes and permanent shed labels](BATCH_BARCODES.md) are a future enhancement. Manual entry uses the same lot and shed identifiers today.

1. Preselect **Shed / షెడ్** and confirm date, time, origin and responsible person. Select the item and a recent **Lot / లాట్** or type its code. Use the same readable lot code on each bag in a batch. Example sticker `M-042 · Complete feed · 28 Apr 2028 · 50 kg`.
2. Show one large **Bags / బస్తాలు** field and the kg per bag for this pack group. Record weighed or declared basis. Use **Add lot / మరో లాట్ జోడించండి** for another lot or size. Enter partial contents as **Loose kg / విడి కిలోలు**. An opened bag contributes only its remaining loose weight.
3. Review the single kg total and destination before **Confirm / నిర్ధారించండి**. Save a unique submission ID. A retry reuses it. A second genuine trip gets a new ID even when the sticker is identical.
4. Record **Loaded / హాపర్‌లో వేసిన మేత** separately if someone witnessed it. At the quick close record remaining full bags by lot and size, plus loose kg. Explicitly confirm **All bags used / బస్తాలన్నీ వాడాం** only after checking. This confirms bag stock is zero. Check the hopper separately.
5. Choose **Empty / ఖాళీ**, **Residual present / మేత మిగిలింది** or **Unknown / తెలియదు**. Record kg only if measured. Enter returns, transfers and spills separately. A lost label, missing price, unknown weight or unexplained difference goes to **Review / పరిశీలన** with a reason.

Workers supply physical facts. The owner or designated supervisor checks prices, costs, adjustments and approves the close. This phase has a supervisor posting adapter and a read-only DBeaver role. Worker authentication and a mobile UI remain outside the implementation.

## How to reproduce and inspect

### What the original implementation did

The pre-change trace for `NTR-CYCLE` on July 5, 2027 is reproducible from the original CSVs.

| Grain | Quantity source and valuation | Expense recognition |
|---|---|---|
| One purchase line | `buy:2027-07-02:mill-input` received 14,658 kg at ₹27.50/kg, ₹4,03,095.00 | Stock receipt only |
| One mill run | `mill:2027-07-02` drew all 14,658 kg, absorbed ₹20,521.20 conversion, lost 293 kg and produced 14,365 kg worth ₹4,23,616.20 | Cost transferred to output |
| One item and store | 980 kg of older milled feed and this run shared a moving average. Just before S2's July 5 withdrawal, 9,043 kg carried ₹2,66,673.60. | Remaining stock retained its value |
| One item, shed and feeding event | `farm/cycle.py` generated 1,042 kg for S2 from age and live birds. `price_feed` in `farm/cycle_load.py` passed it to `Stock.move` in `farm/feed.py`. | The negative `issue` leg at step 447 charged ₹30,728.06 immediately |
| One shed, then one farm day | `fct_shed_cost` added S3's ₹30,728.07 at farm aggregation. `fct_cost_pool` combined ₹61,456.13 of feed, ₹9,600 expenses and ₹17,328.93 release. | ₹88,385.06 ÷ 17,158 commercial eggs = ₹5.151245 each |

The old `mart_cycle_daily` used every `issue` as consumption and `fct_shed_cost` used the same movements for cost. The source identified neither individual draws of the same material nor transfers into bags, counts or equipment. The moving average cannot prove which physical bag was used. Phase 3.1 preserves these simulated direct events and adds separate evidence for new workflows. Earlier saved issues receive a simulated tag only when their source, flock, date, shed, item and quantity agree with the recorded scenario.

Use the prepared checkout, or follow the [Python setup](../README.md#fresh-checkout). All examples are synthetic.

```sh
./run cycle --bagged --seed 20271223
./run cycle --bagged --target qa
./run example
./run test
./run test --target qa
```

The opt-in command builds three temporary 500-day histories and prints a comparison. It leaves the baseline ZIP alone. The generator uses [the original seed settings](../fixtures/cycle.json). [The paired generator](../farm/bag_cycle.py) passes raw observations to the adapter. The simulator keeps its random hopper state in memory. The hidden history receives no hopper readings. During the experiment, the posting adapter skips simulated direct issues for the replaced dates. Tests alone contain the acceptance reference amounts.

**Assumptions for this exercise.** S1 stands for one illustrative rearing location, S2 and S3 are occupied layer sheds and S4 and S5 are vacant layer sheds. The real four layer sheds total 40,000 birds. Their individual capacities and the real number of rearing sheds remain open. The historical baseline retains the earlier four-code fixture. Running the paired experiment uses a dedicated `WH` store for the new bagged stock. Older `FARM_FEED` balances remain on the books. These are distinct stock groups in the experiment, with no inferred disposal. The anonymous mill inputs, lot sizes, prices, conversion cost, initial empty observation and timing are simulation choices. The mill example exercises costing only.

### Posting contract

Use [`submit`](../farm/bags.py) inside the synthetic DEV or QA adapter. A minimal supervisor posting for a registered, occupied shed is shown below. `ledger` must be a scoped `Ledger`. A delivery from the warehouse also needs previously available stock. This example shows an external purchase routed straight to the shed.

```python
from farm.bags import submit

events = [
    dict(id="mobile-001", day="2028-04-28", time="07:00", by="operator",
         kind="receive", destination="S2", lot="EXT-011", item="complete",
         invoice="demo-purchase", receipt_line="line-001", supplier_lot="supplier-77",
         supplier="demo", policy="traced", net_kg=80, landed_inr="2400.00",
         packs=[dict(bags=2, size=40, basis="declared")]),
    dict(id="mobile-002", day="2028-04-28", time="19:00", by="operator",
         kind="close", origin="S2", lines=[dict(lot="EXT-011", loose="12.5")]),
]
submit(ledger, events, reviewer="owner", reason="Checked count", through="2028-04-28")
```

- Use a fresh synthetic farm key for experiments. `through` includes silent days after the first shed observation. For a late check, submit its original effective date and time, a new ID and the review reason. Identical retries are harmless. Changed contents under the same ID fail. Corrections that would reprice or orphan existing movements are blocked for reconciliation. Record a return or compensating transfer with its own ID for a physical reversal.
- Use exact kg as integers or decimal strings. `packs` lists positive bag counts, net kg per bag and `declared` or `weighed`. `loose` is actual kg. For an opened bag specify `open_size` when more than one size could supply the loose withdrawal. Remaining loose stock carries forward. Each full closing count covers **every** remaining lot. An omitted lot in a complete count means zero. A missing session is unknown.
- `receive` records one internal lot per receipt line, including supplier lot when known. Use separate lines on the same invoice for distinct lots. Choose `traced` or `pooled` consistently for each interchangeable item group. For a genuine raw mixture use `mixed=True` on pooled receipts and a draw of `{"lot":"@mix:A","kg":...}` for item A. Candidates remain in `ops.feed_origin`. Scanning a sticker never selects a policy.
- `mill` has an immutable `formula` and `targets`, actual `draws`, `conversion_inr`, `output_kg`, `loss_kg` and the finished lot's packs. A normal run requires positive output. Include eligible mill power and labour here once and exclude them from general overhead. Inventory rate is the carrying value of actual inputs plus conversion, divided by usable kg. The receipt carries the historical price. The recipe carries no prices.
- `transfer` uses `origin`, `destination` and `lines`. Reverse directions for a return. `load` and `spill` consume the specified source pack groups. `close` uses complete `lines`, `all_used=True` or measured `unidentified_kg` for a missing label. For an unresolved weight or price enter `exception` with `origin` and `reason`, retain the count and do not post a fictitious quantity or zero-price receipt.
- `equipment` records the combined hopper and line observation after the bag check. Supported fields include `opening_kg`, `closing_kg`, `visual`, `dispensed_kg`, `equipment_loss_kg` and `removal_kg`. Include a known initial empty observation when appropriate. The adapter infers no opening from a missing record. A meter reading with unknown carrying value remains unpriced.
- The supported unit of review is one end-of-day count and one closing equipment reading per occupied shed, with multiple movements allowed earlier. Order events by local timestamp, submission ID and leg. Provide distinct times for dependent events. Bird records have dates and sequence numbers. Resolve changes of occupancy explicitly. The adapter blocks ambiguous same-day charges and uses the new flock on subsequent occupied dates. Bags remain at the shed through a vacancy.

## Migration and recovery

1. On a fresh checkout use `./run db setup` first. On an existing installation use `./run db start`. The first upgrade automatically saves and checks a private custom-format dump at `.local/postgres-dev/before-bags.dump`. Keep it local. A new installation without an earlier database has no pre-upgrade dump.
2. `./run db build` applies [004_bagged_feed.sql](../migrations/004_bagged_feed.sql) and updates the views. `./run db bags` includes that step and loads the two comparison keys only when absent. This Mac already has the comparisons. The migration retains earlier rows and extends the movement kind check. It adds typed keys, movement attributes, evidence tables, row security and deferred stock and transfer guards. Never edit applied migrations.
3. Use `./run db check`, `.dev/bin/python -m tests.verify_bags` and `.dev/bin/python -m tests.verify_devdb`. The last command needs the original `./run cycle` export. Refresh the DBeaver folders if new objects do not appear.
4. **Return to baseline analysis** by filtering to `NTR-CYCLE` or running `./run cycle`. This preserves all later records. For a report error prefer a forward correction. An older program version cannot interpret new movement types.
5. **Full rollback drill** uses `.dev/bin/python -m tests.verify_bag_backup`. It restores the dump into a separate socket-only QA cluster, refreshes statistics, verifies the original reader totals and removes only its disposable copy. For an actual rollback stop writes, keep a fresh independent backup of current history and disconnect DBeaver. Have the local administrator restore the original dump with `pg_restore --single-transaction --exit-on-error` into a new empty database with the same roles, run `ANALYZE` and compare totals. Preserve the upgraded database under a separate name before switching the validated copy to `layer_dev` during maintenance. Pair it with pre-upgrade commit `f71421b`. Retain later submissions for reconciliation before any future upgrade. No live database swap was performed.

See [the database guide](DATABASE_GUIDE.md#phase-31-feed-records), [acceptance evidence](TEST_RESULTS.md#phase-31-bagged-feed) and [decision record](../DECISIONS.md) for supporting details.
