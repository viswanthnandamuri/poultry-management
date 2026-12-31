-- One application of a receipt to an invoice. Only the allocated amount is additive.
select a.org_id,a.farm_id,a.source_id as receipt_id,a.invoice_id,d.buyer,d.grade,
       d.agreement_id,d.day as pickup_day,i.due_day,r.value_day,r.method,
       a.applied_paise,a.applied_paise/100.0 as applied_inr
from {{ source('ops','allocation') }} a
join {{ source('ops','receipt') }} r using(org_id,farm_id,source_id)
join {{ source('ops','invoice') }} i using(org_id,farm_id,invoice_id)
join {{ source('ops','dispatch') }} d
  on d.org_id=a.org_id and d.farm_id=a.farm_id and d.source_id=a.invoice_id
