-- Allocation keys and reader-facing dates must occur once. Reconcile to each receipt.
with paid as (
    select org_id,farm_id,receipt_id,sum(applied_paise) as applied
    from {{ ref('fct_receipt_allocation') }} group by org_id,farm_id,receipt_id
)
select org_id,farm_id,'farm date' as problem from {{ ref('dim_farm_date') }}
group by org_id,farm_id,day having count(*)<>1
union all
select org_id,farm_id,'allocation' from {{ ref('fct_receipt_allocation') }}
group by org_id,farm_id,receipt_id,invoice_id having count(*)<>1
union all
select org_id,farm_id,'receipt total' from
    (select org_id,farm_id,source_id as receipt_id,amount_paise from {{ source('ops','receipt') }}) r
    full join paid using(org_id,farm_id,receipt_id)
where amount_paise is distinct from applied
union all
select org_id,farm_id,'unapplied receipt' from {{ ref('fct_receipt_balance') }}
where unapplied_inr<>0
union all
select org_id,farm_id,'overlapping agreement' from {{ ref('dim_buyer_terms') }} where has_overlap
union all
select d.org_id,d.farm_id,'agreement version'
from {{ source('ops','dispatch') }} d
left join {{ ref('dim_buyer_terms') }} t using(org_id,farm_id,agreement_id)
where d.agreement_id is not null and (t.agreement_id is null or d.buyer<>t.buyer or d.grade<>t.grade
      or d.day<t.valid_from or (t.valid_to is not null and d.day>=t.valid_to))
