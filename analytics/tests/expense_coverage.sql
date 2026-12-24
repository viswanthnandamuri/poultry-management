-- Validate every service-day slice. A late bill restates rounded original entitlement.
with active as (
    select distinct org_id,farm_id,day from {{ source('ops','feed_move') }} where kind='issue'
), required as (
    select e.org_id,e.farm_id,e.source_id,d.day,e.amount_paise,coalesce(o.amount_paise,0) as prior,
           d.day-e.service_from as elapsed, e.service_to-e.service_from+1 as span
    from {{ source('ops','expense') }} e join active d using (org_id,farm_id)
    left join {{ source('ops','expense') }} o
        on (o.org_id,o.farm_id,o.source_id)=(e.org_id,e.farm_id,e.adjusts)
    where d.day between e.service_from and e.service_to
), allocated as (
    select org_id,farm_id,source_id,day,sum(amount_paise) as posted
    from {{ source('ops','expense_split') }} group by org_id,farm_id,source_id,day
)
select * from required full join allocated using (org_id,farm_id,source_id,day)
where posted is distinct from (
    round((prior+amount_paise)::numeric * (elapsed+1)/span) - round((prior+amount_paise)::numeric * elapsed/span)
    - round(prior::numeric * (elapsed+1)/span) + round(prior::numeric * elapsed/span)
)
