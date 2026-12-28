-- Poultry Farm DEV | Read one wholesale sale from five angles
-- Select one statement at a time in DBeaver. All amounts marked INR are rupees.
-- The example uses the saved synthetic cycle with seed 20271223.

-- 1. What did we agree with W1? No eggs have been sold just by recording terms.
select source_id as agreement_id, buyer, grade, effective_from, effective_until,
       discount_paise, credit_days
from ops.agreement
where org_id = 'ORG-DEMO' and farm_id = 'NTR-CYCLE' and buyer = 'W1';

-- 2. What did the buyer collect, and how was the bill calculated?
-- A walk-in may have no agreement. The posted invoice retains the actual deduction.
select i.invoice_id, d.day, d.buyer, d.grade, d.eggs,
       a.source_id as agreement_id, a.credit_days, i.due_day,
       q.rate_inr as quote_inr, q.basis_eggs,
       a.discount_paise as agreed_discount, i.discount_paise as billed_discount,
       round(i.price_paise / 100.0, 2) as price_per_egg_inr,
       round(d.eggs * i.price_paise / 100.0, 2) as calculated_inr,
       round(i.total_paise / 100.0, 2) as posted_inr
from ops.dispatch d
left join ops.agreement a
  on a.org_id = d.org_id and a.farm_id = d.farm_id and a.source_id = d.agreement_id
join ops.invoice i
  on i.org_id = d.org_id and i.farm_id = d.farm_id and i.invoice_id = d.source_id
join ops.quote q
  on q.org_id = i.org_id and q.farm_id = i.farm_id and q.source_id = i.quote_id
where d.org_id = 'ORG-DEMO' and d.farm_id = 'NTR-CYCLE' and d.day = date '2027-07-05'
order by i.invoice_id;

-- 3. Which day's eggs left storage? July 6 has two cost rows for one invoice.
select source_id as invoice_id, day as pickup_day, laid_day, grade, eggs,
       round(assigned_paise / 100.0, 2) as cost_from_this_day_inr
from report.fct_fifo
where org_id = 'ORG-DEMO' and farm_id = 'NTR-CYCLE' and kind = 'sale'
  and source_id in ('W-2027-07-05', 'W-2027-07-06')
order by day, laid_day;

-- 4. What was the gross profit? Read one row per invoice, after combining its cost rows.
select invoice_id, buyer, grade, eggs, round(invoice_inr, 2) as sales_inr,
       round(cost_of_eggs_sold_inr, 2) as cost_inr,
       round(invoice_inr - cost_of_eggs_sold_inr, 2) as gross_profit_inr
from report.fct_invoice
where org_id = 'ORG-DEMO' and farm_id = 'NTR-CYCLE' and day = date '2027-07-05'
order by invoice_id;

-- 5. When did W1 pay, and how much of the transfer belongs to this invoice?
-- Change the date below to July 12 to see the balance just before the money arrived.
with paid as (
    select a.org_id, a.farm_id, a.invoice_id, max(r.value_day) as last_payment,
           sum(a.applied_paise) as paid_paise
    from ops.allocation a
    join ops.receipt r using (org_id, farm_id, source_id)
    where r.value_day <= date '2027-07-13'
    group by a.org_id, a.farm_id, a.invoice_id
)
select i.invoice_id, i.due_day, p.last_payment,
       round(i.total_paise / 100.0, 2) as billed_inr,
       round(coalesce(p.paid_paise, 0) / 100.0, 2) as received_inr,
       round((i.total_paise - coalesce(p.paid_paise, 0)) / 100.0, 2) as still_owed_inr
from ops.invoice i
left join paid p using (org_id, farm_id, invoice_id)
where i.org_id = 'ORG-DEMO' and i.farm_id = 'NTR-CYCLE' and i.invoice_id = 'W-2027-07-05';
