-- Independently roll up issued amounts and applied cash by their respective business dates.
with flows as (
    select i.org_id,i.farm_id,d.day,i.total_paise as delta
    from {{ source('ops','invoice') }} i join {{ source('ops','dispatch') }} d
      on (d.org_id,d.farm_id,d.source_id)=(i.org_id,i.farm_id,i.invoice_id)
    union all
    select org_id,farm_id,value_day,-applied_paise from {{ source('ops','receipt') }}
    join {{ source('ops','allocation') }} using (org_id,farm_id,source_id)
), balances as (
    select org_id,farm_id,day,sum(coalesce(sum(delta),0)) over
        (partition by org_id,farm_id order by day) as outstanding_paise
    from {{ source('ops','cycle_day') }} left join flows using (org_id,farm_id,day)
    group by org_id,farm_id,day
)
select * from balances full join {{ ref('mart_cycle_daily') }} using (org_id,farm_id,day)
where outstanding_paise is distinct from receivable_inr * 100
