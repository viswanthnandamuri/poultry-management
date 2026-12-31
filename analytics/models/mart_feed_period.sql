-- Standalone manual test histories may have no production calendar. Preserve their observed range.
with base as (
    select s.*, expected or c.farm_id is null as due,c.farm_id is not null as calendar_history,
           observed and not incomplete and cost_kg is not null and selected_inr is not null as priced,
           observed and used_kg is not null and use_inr is not null as valued
    from {{ ref('mart_feed_shed_daily') }} s
    left join (select distinct org_id,farm_id from {{ source('ops','cycle_day') }}) c using(org_id,farm_id)
), stats as (
    select org_id,farm_id,shed,flock,min(day) as first_day,max(day) as last_day,
        count(*) filter(where due) as expected_days,
        count(*) filter(where due and observed) as observed_days,
        count(*) filter(where due and not observed) as absent_days,
        count(*) filter(where not due) as unexpected_days,
        count(*) filter(where due and observed and (cost_kg is null or selected_inr is null)) as unpriced_days,
        count(*) filter(where due and (not priced or incomplete)) as missing_cost_days,
        count(*) filter(where due and not valued) as missing_use_days,
        count(*) filter(where due and observed and used_kg is null) as unknown_use_days,
        count(*) filter(where due and provisional) as provisional_days,
        count(*) filter(where calendar_history and due and provisional) as provisional_calendar_days,
        sum(selected_inr) filter(where due and priced) as covered_cost_inr,
        sum(cost_kg) filter(where due and priced) as covered_kg,
        sum(use_inr) filter(where due and valued) / nullif(sum(used_kg) filter(where due and valued),0) as valued_use_inr_per_kg
    from base group by org_id,farm_id,shed,flock
)
select *, covered_cost_inr/nullif(covered_kg,0) as covered_inr_per_kg,
    case when missing_cost_days<>0 or unexpected_days<>0 then 'Missing cost coverage'
         when covered_kg=0 then 'Zero kg'
         when provisional_calendar_days>0 then 'Provisional feed evidence' end as undefined_reason,
    case when missing_cost_days=0 and unexpected_days=0 and provisional_calendar_days=0
         then covered_cost_inr/nullif(covered_kg,0) end as period_inr_per_kg,
    case when missing_cost_days=0 and unexpected_days=0 and provisional_days=0
         then covered_cost_inr/nullif(covered_kg,0) end as confirmed_inr_per_kg
from stats
