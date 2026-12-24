-- Poultry Farm DEV | full synthetic cycle, seed 20271223
-- Select one statement at a time and use Execute SQL Statement in DBeaver.
-- The business date is in India. Every money column below is in rupees unless marked paise.

-- 1. Start here. Compare the day before pickup, the pickup day and the count day.
select day, closing_birds, all_eggs, commercial_eggs, ending_regular_eggs,
       round(sales_inr, 2) as egg_sales_inr, round(bank_inr, 2) as bank_receipts_inr,
       round(receivable_inr, 2) as unpaid_inr
from report.mart_cycle_daily
where farm_id = 'NTR-CYCLE' and day between date '2027-07-04' and date '2027-07-06'
order by day;

-- 2. Count regular eggs once. Which eggs were available before the 14:00 pickup?
select c.day, c.slot, c.shed, c.source_id, l.eggs,
       sum(l.eggs) over (partition by c.day order by c.slot) as collected_through_slot
from ops.collection c
join ops.collection_line l using (org_id, farm_id, source_id)
where c.farm_id = 'NTR-CYCLE' and c.day = date '2027-07-05' and l.grade = 'regular'
order by c.slot, c.shed;

-- 3. Follow the physical stock. Negative deltas leave storage.
select day, (event_at at time zone 'Asia/Kolkata')::time as local_time, kind, source_id,
       delta as egg_change, on_hand as regular_eggs_left
from ops.stock_run
where farm_id = 'NTR-CYCLE' and grade = 'regular'
  and day between date '2027-07-05' and date '2027-07-06'
order by day, event_at nulls last, (kind <> 'collection'), kind, source_id;

-- 4. A dispatch fixes the selling price. Follow its links to the exact quote and invoice.
select i.invoice_id, d.buyer, (d.pickup_at at time zone 'Asia/Kolkata')::time as pickup_time,
       d.eggs, q.rate_inr as quote_inr, q.basis_eggs, i.discount_paise,
       round(i.price_paise / 100.0, 2) as per_egg_inr,
       round(i.total_paise / 100.0, 2) as invoice_inr, i.due_day
from ops.invoice i
join ops.dispatch d on (d.org_id, d.farm_id, d.source_id) = (i.org_id, i.farm_id, i.invoice_id)
join ops.quote q on (q.org_id, q.farm_id, q.source_id) = (i.org_id, i.farm_id, i.quote_id)
where i.farm_id = 'NTR-CYCLE' and i.invoice_id = 'W-2027-07-05';

-- 5. Check July 5 production cost by shed without multiplying it by session or grade.
select day, shed, live_birds, feed_kg, round(feed_paise / 100.0, 2) as feed_inr,
       round((original_expense_paise + adjustment_paise) / 100.0, 2) as other_inr,
       round(released_paise / 100.0, 2) as rearing_release_inr,
       round((operating_paise + released_paise) / 100.0, 2) as full_cost_inr
from report.fct_shed_cost
where farm_id = 'NTR-CYCLE' and day = date '2027-07-05'
order by shed;

-- 6. Which production days supplied the two pickups? Trace the remaining eggs into July 6.
select day as pickup_day, source_id as invoice_id, laid_day, eggs,
       round(assigned_paise / 100.0, 2) as assigned_cost_inr
from report.fct_fifo
where farm_id = 'NTR-CYCLE' and kind = 'sale'
  and source_id in ('W-2027-07-05', 'W-2027-07-06')
order by day, laid_day;

-- 7. Inspect the physical count and its separate correction.
select day, grade, book, observed, observed - book as difference,
       source_id as count_id, correction_id, reason
from ops.egg_count
where farm_id = 'NTR-CYCLE' and day = date '2027-07-06';

-- 8. Follow the July 5 invoice to the bank. This transfer covers three invoices.
-- Sum the allocation column only. The bank amount belongs to the whole receipt.
select r.value_day, r.source_id as receipt_id, r.method,
       round(r.amount_paise / 100.0, 2) as whole_receipt_inr,
       a.invoice_id, round(a.applied_paise / 100.0, 2) as allocation_inr
from ops.receipt r
join ops.allocation a using (org_id, farm_id, source_id)
where r.farm_id = 'NTR-CYCLE' and r.source_id = 'bank:2027-07-13'
order by a.invoice_id;
