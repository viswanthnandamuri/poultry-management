# Batch barcodes for feed inventory

**Future enhancement · Owner preference recorded 2026-12-29.** Use one reusable identifier per raw material purchase lot or manufactured feed batch and a permanent identifier for each shed. Phase 3.1 supports manual records today. Barcode generation, printing software, scanning, hardware choices and individual bag serial numbers are deferred.

## What stays the same and what changes

Imagine the mill produces 100 bags from batch `M-042`. All 100 bags can carry copies of the same barcode. A worker can select `M-042` again tomorrow to move more feed. Each confirmed trip gets a new transaction ID. If the phone retries yesterday's trip, it resends the original transaction ID and contents.

| What the worker identifies | Existing record | Rule for future labels |
|---|---|---|
| Raw material lot | `ops.feed_lot.lot_code` linked by `purchase_id` to `ops.feed_purchase.source_id` | Assign a distinct internal code to each purchase lot. Keep separate lots of the same ingredient on separate receipt lines, even on one invoice. Retain the supplier's lot as supporting information. |
| Finished batch | `ops.feed_lot.lot_code` linked by `batch_id` to `ops.mill_batch.source_id` | Use the finished lot code on every copy. The current model has one output lot per run. A new run gets a new lot code, even if the recipe stays the same. |
| Shed | `ops.shed.shed` | Keep the label with the physical shed through flock changes. Resolve the flock from placement records when feed is used. |
| Confirmed operation | `ops.feed_event.event_id` | Use a new ID for every genuine operation, including a return or reversal. Preserve it across retries. |
| Individual inventory movement | `ops.feed_move.event_id` plus `leg` | Every signed ledger entry has its own identity. One transfer of two lots normally creates four legs, one out and one in per lot. |

Every key above includes `org_id` and `farm_id`. Short codes such as `M-042` can occur in several farms. A future scan must resolve the record type, organization, farm and stable identifier, and verify that they match the active operation. A foreign, unknown, ambiguous or wrong-type label must stop the selection. Keep retired identifiers reserved for their original records.

## One posting path

Manual selection and a future scan should fill the same fields. Selecting, rescanning or reprinting a label has no inventory effect. The worker reviews quantities and confirms once. Both entry methods must use the same [submission and stock checks](../farm/bags.py) and [transaction and retry rules](../farm/load.py).

1. **At the mill**, select each raw lot and enter the actual kg withdrawn from it. Keep one draw per lot, including multiple lots of the same ingredient. Use the existing pack and loose-kg fields. When several bag sizes are available, identify the size opened. Retain the remainder as loose stock. For physically mixed material, use the recorded pool and keep possible origins. Scanning an old sticker cannot establish the proportions of a mixture.
2. **For distribution**, select the source, scan or type the permanent shed code, then add each manufactured lot and quantity. Keep bag size and net weight separate from batch identity. Review the total kg, individual lines and destination before confirming. A repeated scan in a draft should focus the existing lot and pack group so an accidental second scan cannot silently double the quantity.
3. **At confirmation**, issue one transaction ID and save the exact submission for retries. Check the combined withdrawals against stock available at the source at the effective time in Asia/Kolkata, including earlier lines of the same submission. Recheck inside the farm transaction even if a phone previously displayed enough stock. If any line fails, the entire operation rolls back. No partial delivery is posted.
4. **After a timeout**, retry with the same ID and unchanged contents. A changed submission with an existing ID is rejected. A second genuine trip can use identical lots and quantities with a fresh ID. Keep scanner-specific details outside the business fields used for retry comparison.

The existing [inventory constraints](../migrations/004_bagged_feed.sql) protect the ledger. A transfer moves kg and carrying value between locations. A shed scan proves neither loading nor consumption. The [feed evidence rules](BAGGED_FEED.md#how-the-evidence-is-selected) still govern provisional cost, hopper disappearance and cost per egg. The label cannot change a lot's valuation policy or historical price.

## Worked example

These quantities were checked through the existing manual posting path in disposable DEV. They are independent of the saved DBeaver scenarios.

| Operation | Physical action | Result |
|---|---|---|
| `RUN-042` and `RUN-043` | Draw 60 kg and 40 kg from lots `A-121` and `A-122` of one ingredient, then 40 kg and 60 kg in the second run. Each run loses 2 kg. | Finished lots `M-042` and `M-043` each start with 98 kg. |
| `T-101` | Send 40 kg of M-042 and 12.5 kg of M-043 to S2. Retry with the same ID. | S2 receives 52.5 kg once. Four movement legs balance to zero net transfer value. |
| `T-102` | Send another 7.5 kg of M-042 to S2. | Total deliveries to S2 reach 60 kg. The warehouse has 50.5 kg of M-042 and 85.5 kg of M-043. |
| `T-103` | Request 25 kg and 26 kg of M-042 together. | The request exceeds the warehouse balance by 0.5 kg. Both lines roll back. |

The example has no shed close or hopper reading. Those 60 kg establish the delivered quantity only. Loading and use remain unknown.

## Before enabling scanning

Verify that manual and scanned versions of the same facts produce identical quantities, valuations and costs. Test reprinted labels, mixed pack sizes, shed changes between flocks, wrong-farm scans, damaged labels, retries after a timeout and two workers attempting to withdraw the last stock concurrently. Keep manual entry available throughout.

Individual bag serialization remains optional. Reconsider it if a specific audit or loss investigation needs the history of one bag and the benefit justifies labeling and tracking every bag. The batch code should remain the link to production and purchasing history.
