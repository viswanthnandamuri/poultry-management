-- Balance on each day with buyer activity, at bank value date for settlements.
with changes as (
    select org_id, farm_id, buyer, day, invoice_inr as amount from {{ ref('fct_invoice') }}
    union all
    select a.org_id, a.farm_id, d.buyer, r.value_day, -a.applied_paise / 100.0
    from {{ source('ops','allocation') }} a
    join {{ source('ops','receipt') }} r using (org_id, farm_id, source_id)
    join {{ source('ops','dispatch') }} d
      on (d.org_id, d.farm_id, d.source_id) = (a.org_id, a.farm_id, a.invoice_id)
)
select org_id, farm_id, buyer, day,
       sum(sum(amount)) over (partition by org_id, farm_id, buyer order by day) as outstanding_inr
from changes group by org_id, farm_id, buyer, day
