-- Receipt totals stay at their own grain, including receipts with no allocations.
with applied as (
    select org_id,farm_id,receipt_id,sum(applied_paise) as applied_paise,count(*) as allocations
    from {{ ref('fct_receipt_allocation') }} group by org_id,farm_id,receipt_id
)
select r.org_id,r.farm_id,r.source_id as receipt_id,r.value_day,r.method,
       coalesce(a.allocations,0) as allocations,r.amount_paise/100.0 as receipt_inr,
       coalesce(a.applied_paise,0)/100.0 as applied_inr,
       (r.amount_paise-coalesce(a.applied_paise,0))/100.0 as unapplied_inr
from {{ source('ops','receipt') }} r left join applied a
  on (a.org_id,a.farm_id,a.receipt_id)=(r.org_id,r.farm_id,r.source_id)
