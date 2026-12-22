select d.source_id
from {{ source('ops','dispatch') }} d
left join {{ source('ops','invoice') }} i
  on (d.org_id, d.farm_id, d.source_id) = (i.org_id, i.farm_id, i.invoice_id)
left join {{ source('ops','quote') }} q
  on (i.org_id, i.farm_id, i.quote_id) = (q.org_id, q.farm_id, q.source_id)
left join {{ source('ops','agreement') }} a
  on (d.org_id, d.farm_id, d.agreement_id) = (a.org_id, a.farm_id, a.source_id)
where q.day is distinct from d.day or i.price_paise <> round(q.per_egg_paise - i.discount_paise)
   or i.discount_paise <> coalesce(a.discount_paise,0) or i.due_day <> d.day + coalesce(a.credit_days,0)
   or i.total_paise <> d.eggs::bigint * i.price_paise
   or d.buyer <> a.buyer or d.grade <> a.grade or d.day < a.effective_from or d.day >= a.effective_until
