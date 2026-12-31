-- Phase 5 | Read-only. Run one numbered statement at a time as farm_reader.
-- Choose one farm, then one period type per comparison. Monday starts the week.

-- 1. Monthly trend. Keep sales, receipts and stock losses distinct.
select org_id,farm_id,period_type,period_start,period_end,cutoff_day,covered_days,is_partial,is_complete,
       all_eggs,commercial_eggs,sold_eggs,gift_eggs,reject_eggs,stock_loss_eggs,
       laying_feed_inr,production_cost_inr,feed_inr_per_commercial_egg,
       cost_per_commercial_egg_inr,cost_per_collected_egg_inr,undefined_reason,
       sales_inr,cost_of_eggs_sold_inr,gross_profit_inr,stock_loss_inr,spent_hen_income_inr,
       receipts_inr,receivable_inr,closing_birds,closing_eggs,closing_feed_kg,closing_feed_inr
from report.mart_farm_period
where org_id='ORG-DEMO' and farm_id='NTR-CYCLE' and period_type='month'
  and period_start between date '2027-06-01' and date '2027-07-01'
order by period_start;

-- 2. Explain July sales versus money received. Both differences should be zero.
select org_id,farm_id,period_start,opening_ar_inr,sales_inr,cash_inr,bank_inr,receipts_inr,
       sales_inr-receipts_inr as sales_less_receipts_inr,receivable_inr as closing_ar_inr,
       ar_change_inr,opening_ar_inr+sales_inr-receipts_inr-receivable_inr as difference_inr,
       sales_inr-cost_of_eggs_sold_inr-gross_profit_inr as profit_difference_inr
from report.mart_farm_period
where org_id='ORG-DEMO' and farm_id='NTR-CYCLE' and period_type='month'
  and period_start=date '2027-07-01';

-- 3. Trace the commercial egg cost to each shed. Sum cost and eggs before division.
select org_id,farm_id,period_start,shed,flock,stage,commercial_eggs,laying_feed_inr,
       original_lay_expense_inr,expense_adjustment_inr,rearing_release_inr,production_cost_inr,
       feed_inr_per_commercial_egg,cost_per_commercial_egg_inr,
       round(sum(production_cost_inr) over w/nullif(sum(commercial_eggs) over w,0),6) as weighted_farm_rate,
       supported_g_per_bird,supported_kg_per_dozen,selected_inr_per_kg,
       purchased_share,milled_share,identified_kg,selected_kg,affected_days,is_complete
from report.mart_shed_period
where org_id='ORG-DEMO' and farm_id='NTR-CYCLE' and period_type='month' and stage='lay'
  and period_start=date '2027-07-01'
window w as (partition by org_id,farm_id,period_type,period_start)
order by shed,flock;

-- 4. Which invoices were still unpaid at close? Change the cutoff in one place.
-- Earlier bank dates count. Later allocations must not leak back into this answer.
with choice(org_id,farm_id,buyer,cutoff) as (
    values ('ORG-DEMO','NTR-CYCLE','W1',date '2027-07-31')
), payments as (
    select org_id,farm_id,buyer,invoice_id,sum(applied_inr) as paid_inr,
           array_agg(receipt_id order by value_day,receipt_id) as receipt_ids
    from report.fct_receipt_allocation join choice using(org_id,farm_id,buyer)
    where value_day<=cutoff group by org_id,farm_id,buyer,invoice_id
), open_items as (
    select org_id,farm_id,buyer,cutoff,invoice_id,i.day as pickup_day,due_day,invoice_inr,receipt_ids,
           coalesce(paid_inr,0) as applied_inr,invoice_inr-coalesce(paid_inr,0) as outstanding_inr,
           greatest(cutoff-due_day,0) as days_overdue
    from report.fct_invoice i join choice using(org_id,farm_id,buyer)
    left join payments using(org_id,farm_id,buyer,invoice_id)
    where i.day<=cutoff and i.invoice_inr>coalesce(paid_inr,0)
)
select *,sum(outstanding_inr) over (partition by org_id,farm_id,buyer,cutoff) as total_due_inr
from open_items order by due_day,invoice_id;

-- 5. Historical selling price and FIFO cost for the July 5 wholesale pickup.
select i.org_id,i.farm_id,i.buyer,i.invoice_id,i.day,d.pickup_at,i.grade,i.eggs,
       t.agreement_id,t.valid_from,t.valid_to,t.has_overlap,t.credit_days,i.due_day,
       i.quote_id,q.revision,q.rate_inr,q.basis_eggs,i.discount_paise,i.price_paise_per_egg,
       i.invoice_inr,i.cost_of_eggs_sold_inr,i.invoice_inr-i.cost_of_eggs_sold_inr as egg_margin_inr,
       i.prior_day_eggs,i.prior_day_cost_inr
from report.fct_invoice i
join ops.dispatch d on (i.org_id,i.farm_id,i.invoice_id)=(d.org_id,d.farm_id,d.source_id)
join ops.quote q on (i.org_id,i.farm_id,i.quote_id)=(q.org_id,q.farm_id,q.source_id)
left join report.dim_buyer_terms t on (t.org_id,t.farm_id,t.agreement_id)=(d.org_id,d.farm_id,d.agreement_id)
where i.org_id='ORG-DEMO' and i.farm_id='NTR-CYCLE' and i.invoice_id='W-2027-07-05';

-- 6. Follow this invoice's bank deposits to every invoice they paid.
-- The last three columns describe one whole receipt and can repeat across invoices.
select a.org_id,a.farm_id,a.receipt_id,a.value_day,a.method,a.buyer,a.invoice_id,a.applied_inr,
       b.receipt_inr,b.allocations,b.unapplied_inr
from report.fct_receipt_allocation a join report.fct_receipt_balance b using(org_id,farm_id,receipt_id)
where a.org_id='ORG-DEMO' and a.farm_id='NTR-CYCLE' and exists (
    select 1 from report.fct_receipt_allocation v
    where (v.org_id,v.farm_id,v.receipt_id)=(a.org_id,a.farm_id,a.receipt_id) and v.invoice_id='W-2027-07-05'
) order by a.value_day,a.receipt_id,a.invoice_id;

-- 7. Compare the alternative histories side by side. Never total the two farms.
select org_id,farm_id,day,shed,flock,delivered_kg,loaded_kg,equipment_open_kg,equipment_close_kg,
       used_kg,basis,selected_inr,provisional,review_reason,lot_codes
from report.mart_feed_shed_daily
where org_id='ORG-DEMO' and farm_id in ('NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
  and shed='S2' and flock='SIM-01' and day between date '2028-04-28' and date '2028-04-30'
order by farm_id,day;

-- 8. Review one farm day across all sheds. Delivery means use remains unknown.
select org_id,farm_id,period_start,expected_shed_days,absent_shed_days,unpriced_shed_days,
       provisional_shed_days,provisional_days,unknown_use_shed_days,affected_days,
       delivery_proxy_inr,selected_feed_inr,supported_kg,supported_g_per_bird,
       unresolved_equipment_kg,is_partial,is_complete
from report.mart_farm_period
where org_id='ORG-DEMO' and farm_id='NTR-BAGS-VISIBLE'
  and period_type='day' and period_start=date '2028-04-30';

-- 9. See buyer aging and the settlement tail. Current includes amounts due today.
select org_id,farm_id,buyer,day,opening_ar_inr,sales_inr,bank_applied_inr,cash_applied_inr,
       closing_ar_inr,current_inr,overdue_inr
from report.mart_buyer_daily
where org_id='ORG-DEMO' and farm_id='NTR-CYCLE' and buyer='W1'
  and day>=date '2028-05-01' order by day;

-- 10. Check receipts for out-of-balance allocations and terms for overlapping dates.
select org_id,farm_id,'receipt' as issue,receipt_id as source_id,unapplied_inr
from report.fct_receipt_balance
where org_id='ORG-DEMO' and farm_id='NTR-CYCLE' and unapplied_inr<>0
union all
select org_id,farm_id,'agreement',agreement_id,null
from report.dim_buyer_terms
where org_id='ORG-DEMO' and farm_id='NTR-CYCLE' and has_overlap;
